"""First-divergence dominance audit and independent transfer of the 1/32 queue."""

import json

from .guard_dispatch import D, paired, read, require, verify
from .guard_scale import trace


def point(f):
    g, u, d = f
    return g, g / max(d, 1e-12), u


def cover(x, anchors):
    return any(all(a <= b for a, b in zip(x, p, strict=True)) for p in anchors)


def cohort(src, train=False):
    if "trial" in src:  # C has separately stored arms
        rows = src["trial"]["rows"]
        cold = {r["idx"]: r["hot"] for r in rows if r["arm"] == "cold" and "hot" in r}
        return [
            (r["hot"], cold[r["idx"]])
            for r in rows
            if r["arm"] == "direction" and "hot" in r
        ]
    return [
        (r["hot"], r["cold"])
        for r in src["rows"]
        if "hot" in r and (r["idx"] < 56) == train
    ]


def anchors(pairs):
    result = []
    for h, c in pairs:
        for f, a, b in zip(h["features"], h["ids"], c["ids"], strict=True):
            if a != b:
                j = next(i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y)
                result.append(point(f[j]))
    return result


def frontier(src, trial=None):
    A = anchors(cohort(src, True))
    test = cohort({"trial": trial} if trial else src)
    require(len(test) == 42)
    B = anchors(test)
    out = {}
    for name, ref in [("calibrated", A), ("retrospective", B)]:
        for dims in (1, 2, 3):
            pts = [x[:dims] for x in ref]
            times = []
            bad = redundant = missed = 0
            for h, c in test:
                first = min(
                    (
                        j + 1
                        for fs in h["features"]
                        for j, f in enumerate(fs)
                        if cover(point(f)[:dims], pts)
                    ),
                    default=33,
                )
                times.append(first)
                bad += int(h["ids"] != c["ids"])
                redundant += int(first <= 32 and h["ids"] == c["ids"])
                missed += int(first > 32 and h["ids"] != c["ids"])
            out[name + str(dims)] = {
                "flips": len(B),
                "bad_batches": bad,
                "first_uncovered": sum(not cover(f[:dims], pts) for f in B),
                "redundant": redundant,
                "missed_batches": missed,
                "triggered": sum(t <= 32 for t in times),
                "first_alarm": times,
            }
    return out


def stop(src, ref):
    require(
        all(
            src[k] == ref[k]
            for k in (
                "gpu",
                "model",
                "torch",
                "version",
                "token_budget",
                "input_sha256",
            )
        )
    )
    require(
        src["risk_threshold"] == ref["thresholds"][0] == 1 / 64
        and len(src["rows"]) == 42
    )
    original = {r["idx"]: r for r in ref["rows"] if "arm" not in r}
    out = {}
    for k in ("native", "full", "early"):
        rows = [r for r in src["rows"] if r["arm"] == k]
        require([r["idx"] for r in rows] == list(range(56, 112, 4)))
        times = []
        peaks = []
        wrong = retry = fp = steps = 0
        for r in rows:
            j = r["idx"]
            prime = r["prime"]
            width = len(original[j]["prime"]["ids"])
            verify(prime, width, 0)
            require(
                prime["ids"] == original[j]["prime"]["ids"] and len(r["batch"]) == 3
            )
            ms = prime["ms"]
            peaks.append(prime["peak"])
            for i, b in enumerate(r["batch"], 1):
                d, v = b["draft"], b["retry"]
                hot = original[j + i]["hot"]
                cold = original[j + i]["cold"]["ids"]
                alarm = min(
                    (
                        t + 1
                        for fs in hot["features"]
                        for t, f in enumerate(fs)
                        if f[0] <= 1 / 64
                    ),
                    default=33,
                )
                fire = k != "native" and alarm <= 32
                require(bool(v) == fire)
                n = alarm - 1 if fire and k == "early" else 32
                if k == "early":
                    require(d["steps"] == min(32, alarm) and d["halted"] == fire)
                verify(d, width, hot["hit"], n)
                require(d["ids"] == [a[:n] for a in hot["ids"]])
                steps += d.get("steps", 32)
                ms += d["ms"] + b["check_ms"]
                peaks.append(d["peak"])
                if fire:
                    verify(v, width, 0)
                    retry += 1
                    fp += int(hot["ids"] == cold)
                    ms += v["ms"]
                    peaks.append(v["peak"])
                wrong += sum(a != z for a, z in zip((v or d)["ids"], cold, strict=True))
            times.append(round(ms, 4))
        out[k] = {
            "errors": wrong,
            "calls": retry,
            "redundant": fp,
            "steps": steps,
            "total_s": round(sum(times) / 1000, 3),
            "group_ms": times,
            "peak": round(max(peaks), 3),
        }
    for k in ("native", "full"):
        out["early"]["vs_" + k] = paired(out["early"]["group_ms"], out[k]["group_ms"])
    return out


def report():
    src = read("audit7")
    require(
        src["risk_threshold"] == 1 / 32
        and src["arms"] == read("post7")["arms"]
        and src["pool"] == 78
    )
    return {
        "queue": trace(src, src, "audit"),
        "stop": stop(read("stop7"), read("dir7")),
        "frontier": {k: frontier(read(k)) for k in ("dir-q", "dir-s", "dir7")}
        | {"trial": frontier(read("dir-q"), read("trial"))},
    }


if __name__ == "__main__":
    (D / "frontier20.json").write_bytes(
        (json.dumps(report(), indent=2) + "\n").encode()
    )
