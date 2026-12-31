"""Independent CPU checks for the 7B AWQ extension and position-sensitive dispatch."""

import json
from collections import Counter

from .guard_dispatch import D, direction, read, require, service, verify


def geometry(src, main):
    require(
        all(
            src[k] == main[k]
            for k in ("model", "input_sha256", "version", "torch", "gpu")
        )
    )
    picked = {
        80 * r["block"] + job["jobs"][0]: job["call"]["ids"]
        for r in main["rows"]
        if r["arm"] == "p0"
        for job in r["retries"]
        if len(job["jobs"]) == 1
    }
    require(sorted(picked) == [r["idx"] for r in src["rows"]])
    ref = {r["block"]: r["final"] for r in main["rows"] if r["arm"] == "cold"}
    result = []
    for r in src["rows"]:
        j = r["idx"]
        pos = j % 4
        orig = ref[j // 80][j % 80]
        cases = r["cases"]
        for v in cases.values():
            verify(v, 4, 0)
        require(cases["0"]["ids"] == ref[j // 80][j % 80 - pos : j % 80 - pos + 4])
        require(cases["4"]["ids"] == picked[j])
        shifted = [cases[str((pos - i) % 4)]["ids"][i] for i in range(4)]
        same = cases["4"]["ids"]
        result.append(
            {
                "idx": j,
                "lane": pos,
                "rotate_changes": [i for i, t in enumerate(shifted) if t != orig],
                "duplicate_changes": [i for i, t in enumerate(same) if t != orig],
                "different_peers": [i for i in range(4) if shifted[i] != same[i]],
            }
        )
    return result


def trace(src, base, cohort="next"):
    require(
        all(
            src[k] == base[k]
            for k in ("model", "input_sha256", "version", "torch", "gpu")
        )
    )
    result = service(src, base, cohort)
    for r in src["rows"]:
        k = r["arm"]
        a = result[k]
        if k.startswith(("l", "p", "a")):
            jobs = [i for retry in r["retries"] for i in retry["jobs"]]
            counts = Counter(i % 4 for i in jobs)
            minimum = (
                max(counts.values(), default=0)
                if k.startswith("l")
                else (len(jobs) + 3) // 4
            )
            require(minimum <= len(r["retries"]) <= len(jobs))
            a.setdefault("offline_minimum", []).append(minimum)
            a.setdefault("positions", []).append([counts[i] for i in range(4)])
    return result


def bracket(features, case):
    """Necessary and sufficient rejection tests from archived partial labels."""
    maxima = case["maxima"]
    last = case["last"]
    n = case["end"]
    require(len(features) == 32 and 1 <= n <= 32)
    require(all(0 <= a <= b for a, b in zip(last, maxima, strict=True)))
    fs = features[:n]

    def reject(f, e):
        g, u, d = f
        return g <= d * e[0] + e[1] or u <= e[2]

    forced = (
        reject(fs[-1], last)
        or any(g <= 0 for g, _, _ in fs)
        or all(g <= d * maxima[0] for g, _, d in fs)
        or max(g for g, _, _ in fs) <= maxima[1]
        or max(u for _, u, _ in fs) <= maxima[2]
    )
    possible = any(reject(f, maxima) for f in fs)
    require(not forced or possible)
    return forced, possible


def oracle(src):
    out = {}
    for unit in ("rows", "batches"):
        total = forced = possible = 0
        for r in src["rows"]:
            if "arm" in r or r["idx"] < 56 or "hot" not in r:
                continue
            flags = []
            for a, b, f, c in zip(
                r["cold"]["ids"],
                r["hot"]["ids"],
                r["hot"]["features"],
                r["cases"],
                strict=True,
            ):
                lo, hi = bracket(f, c)
                if a != b:
                    require(lo)
                else:
                    require(c["end"] == 32)
                    flags.append((lo, hi))
            if unit == "batches":
                if r["cold"]["ids"] != r["hot"]["ids"]:
                    continue
                flags = [(any(l for l, h in flags), any(h for l, h in flags))]
            total += len(flags)
            forced += sum(l for l, h in flags)
            possible += sum(h for l, h in flags)
        out[unit] = {"compatible": total, "lower": forced, "upper": possible}
    return out


def projection_audit(src):
    """Compare deployable fixed limits with retrospective, step-specific tests."""
    cap = [0.0, 0.0, 0.0]
    counts = Counter()
    whole = Counter()
    for r in src["rows"]:
        if "arm" in r or "hot" not in r:
            continue
        train = r["idx"] < 56
        batch = set()
        for a, b, f, c in zip(
            r["cold"]["ids"],
            r["hot"]["ids"],
            r["hot"]["features"],
            r["cases"],
            strict=True,
        ):
            seq = c["steps"]
            require(
                len(seq) == c["end"]
                and seq[-1][:3] == c["last"]
                and [max(v) for v in zip(*seq)][:3] == c["maxima"]
            )
            flags = set()
            for (g, u, d), (norm, e, t, s, l) in zip(f[: len(seq)], seq, strict=True):
                require(abs(s) <= norm * d * 1.0001 + 1e-10 and abs(l) <= t)
                require(d > 0 or s == 0)
                vals = [s / d if d else 0, e, l]
                if train:
                    cap = list(map(max, cap, vals))
                    continue
                if g <= d * norm + e or u <= t:
                    flags.add("norm")
                if g <= s + e or u <= t:
                    flags.add("signed_only")
                if g <= d * norm + e or u <= l:
                    flags.add("tail_only")
                if g <= s + e or u <= l:
                    flags.add("both")
                if any(v > k for v, k in zip(vals, cap, strict=True)):
                    flags.add("outside")
                if g <= d * cap[0] + cap[1] or u <= cap[2]:
                    flags.add("estimated")
            if not train:
                counts["beyond"] += int("outside" in flags)
                if a == b:
                    counts.update(flags)
                    batch.update(flags)
                else:
                    require({"norm", "signed_only", "tail_only", "both"} <= flags)
                    require("estimated" in flags or "outside" in flags)
        if not train and r["cold"]["ids"] == r["hot"]["ids"]:
            whole.update(batch)
    require(cap == src["projection"])
    return {"calibration": cap, "rows": dict(counts), "batches": dict(whole)}


def report():
    base = read("queue7")
    post = read("post7")
    hold = read("hold7")
    require(
        post["risk_threshold"] == 1 / 32
        and hold.get("risk_threshold", 1 / 64) == 1 / 64
    )
    for a in ("cold", "native"):
        require(
            {r["block"]: r["final"] for r in post["rows"] if r["arm"] == a}
            == {r["block"]: r["final"] for r in hold["rows"] if r["arm"] == a}
        )
    return {
        "projection": projection_audit(read("dir7")),
        "oracle": {k: oracle(read(k)) for k in ("dir-q", "dir-s", "dir7")},
        "posthoc": trace(post, hold, "hold"),
        "holdout": trace(read("hold7"), read("hold7"), "hold"),
        "position": geometry(read("geometry7"), base),
        "service": {
            k: trace(read(k), base) for k in ("queue7", "lane7", "full7", "bi7")
        },
        "direction": direction(read("dir7"), "reduced"),
    }


if __name__ == "__main__":
    (D / "scale.json").write_bytes((json.dumps(report(), indent=2) + "\n").encode())
