"""Audit three paired interventions and the loopback replay without a GPU."""

import json
import math
import random
from pathlib import Path
from statistics import mean, median

from .probe_run import CASES, POLICIES
from .turn_audit import effect, failures, metrics, require, validate
from .turn_audit import load as previous

D = Path(__file__).resolve().parents[1] / "results/probes"


def load(k):
    return json.loads((D / (k + ".json")).read_text())


def raw(k):
    d = load(k)
    ref = previous("turns")
    require(
        d["study"] == k
        and all(
            d[a] == ref[a] for a in ("gpu", "version", "model", "torch", "cuda", "seed")
        )
    )
    meta = previous("inputs") if k in ("cross", "repair", "repair2") else load("inputs")
    require(d["input_sha256"] == meta["sha256"])
    return d["rows"]


def cross(rows):
    old = previous("turns")["rows"]
    short = {
        r["idx"]: r["final"]
        for t in previous("service")["rows"]
        if t["arm"] == "hot"
        for r in t["groups"]
    }
    arms = [
        a + "_" + b for a in ("short", "aligned", "real") for b in ("native", "pack")
    ]
    require([r["idx"] for r in rows] == CASES)
    for r in rows:
        j = r["idx"]
        x = previous("inputs")["rows"][j]
        b = len(x["keys"])
        require(
            sorted(r["order"]) == sorted(arms)
            and r["keys"] == x["keys"]
            and r["l"] == x["l"]
        )
        validate(r["cold"], b, 0)
        for a in arms:
            validate(r[a]["prime"], b, 0, 32 if a.startswith("real") else 1)
            validate(r[a], b, x["l"] - x["s"])
            require(bool(r[a]["patches"]) == a.endswith("pack"))
            require(bool(r[a]["prime"]["patches"]) == a.startswith("aligned"))
        for a, k in (
            ("cold", "cold"),
            ("real_native", "first_hot"),
            ("real_pack", "first_pack"),
        ):
            require(r[a]["ids"] == old[j][k]["ids"])
        for btype in ("native", "pack"):
            for attr in ("ids", "path"):
                require(r["aligned_" + btype][attr] == r["real_" + btype][attr])
        if j < 40:
            require(r["short_native"]["ids"] == short[j])
    fail = failures(rows, arms)
    for x in fail:
        x["batch"] = CASES[x["batch"]]
    return {
        "paths": {k: metrics([{**r, "both": r[k]} for r in rows]) for k in arms},
        "failures": fail,
    }


def swaps(rows, ref):
    lane, key, w, a2 = {
        29: (3, "math-277", 10061, 6771),
        17: (1, "math-3611", 5512, 5338),
    }[ref["idx"]]
    require(len(rows) == 22 and ref["keys"][lane] == key)
    by = {}
    for r in rows:
        s = r["source"]
        a = r["action"]
        lo, hi = r["range"]
        require(r["idx"] == f"{s}-{a}-{lo}-{hi}" and r["lane"] == lane)
        validate(r["prime"], 4, 0, 1)
        validate(r["gen"], 4, 1728, 1)
        tok = r["gen"]["ids"][lane][0]
        p, q = r["pair"]
        if tok in (w, a2):
            require((p > q) == (tok == w) and 0 <= r["gap"] <= abs(p - q))
        by[s, a, lo, hi] = [tok, p - q, r["gap"]]
    require(len(by) == 22)
    for s, other in (("real", "short"), ("short", "real")):

        def check(action, target, s=s):
            row = next(r for r in rows if r["idx"] == f"{s}-{action}-0-48")
            require(row["distance"][target] == [0, 0])
            require(by[s, action, 0, 48] == by[target, "capture", 0, 48])
            require(by[s, action, 0, 48][0] == ref[target + "_native"]["ids"][lane][0])

        check("self", s)
        check("kv", other)
    diffs = next(r["input_diff"] for r in rows if r["action"] == "self")
    return {
        "nonzero": [sum(v > 0 for v in col) for col in zip(*diffs)],
        "max": [max(col) for col in zip(*diffs)],
        "pairs": {
            f"{a}-{l}-{h}": [v, by["short", a, l, h]]
            for (s, a, l, h), v in by.items()
            if s == "real"
        },
    }


def errors(meta, ids, ref):
    return [k for k, x, y in zip(meta["keys"], ids, ref, strict=True) if x != y]


def check_call(k, x, t):
    h = t["l"] - t["s"] if t["turn"] and k != "cold" else 0
    b = len(t["keys"])
    d = x["draft"]
    r = x["retry"]
    validate(d, b, h)
    require(bool(d["patches"]) == bool(h and k == "pack"))
    gap = d["gap"]
    gate = bool(h and k in ("tie", "margin"))
    require((gap is not None) == gate)
    if gate:
        require(math.isfinite(gap) and gap >= 0)
    require((r is not None) == (gate and gap <= (0 if k == "tie" else 1 / 32)))
    if r is not None:
        validate(r, b, 0)
        require(r["patches"] == 0)
    require(x.get("ids", x.get("final")) == (r or d)["ids"])
    return d["ms"] + (r["ms"] if r else 0), max(d["peak"], r["peak"] if r else 0)


def screen(rows):
    meta = load("inputs")["rows"]
    keys = [k for t in meta for k in t["keys"]]
    require(len(rows) == len(meta) == 56 and len(set(keys)) == len(keys) == 184)
    for f in ("turns/inputs", "slots/inputs", "kernel/awq14"):
        require(
            set(keys).isdisjoint(
                k
                for t in json.loads((D.parent / (f + ".json")).read_text())["rows"]
                for k in t["keys"]
            )
        )
    for j, (r, t) in enumerate(zip(rows, meta, strict=True)):
        require(
            j == r["idx"]
            and (t["group"], t["turn"]) == divmod(j, 4)
            and sorted(r["order"]) == sorted(POLICIES)
        )

    def stats(k):
        times = []
        peaks = []
        fails = []
        positives = []
        counts = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
        for r, t in zip(rows, meta, strict=True):
            x = r[k]
            ms, peak = check_call(k, x, t)
            times.append(ms)
            peaks.append(peak)
            ref = r["cold"]["ids"]
            bad = errors(t, x["draft"]["ids"], ref)
            fails.extend(errors(t, x["ids"], ref))
            if not t["turn"]:
                require(not bad)
                continue
            if k in ("tie", "margin"):
                require(x["draft"]["ids"] == r["native"]["ids"])
                require(r["tie"]["draft"]["gap"] == r["margin"]["draft"]["gap"])
                retry = x["retry"] is not None
                counts[
                    ("t" if retry == bool(bad) else "f") + ("p" if retry else "n")
                ] += 1
                if bad:
                    positives.append([r["idx"], bad, x["draft"]["gap"], retry])
        return {
            "ms": round(sum(times), 3),
            "peak": round(max(peaks), 3),
            "errors": fails,
            "by_group": [sum(times[j : j + 4]) for j in range(0, 56, 4)],
            "confusion": counts if positives or k in ("tie", "margin") else None,
            "positive": positives,
        }

    res = {k: stats(k) for k in POLICIES}
    for x in res.values():
        for ref in ("native", "cold"):
            rng = random.Random(13441)

            def delta(idx, x=x, ref=ref):
                return effect(
                    sum(x["by_group"][i] for i in idx),
                    sum(res[ref]["by_group"][i] for i in idx),
                )

            dist = sorted(delta(rng.choices(range(14), k=14)) for _ in range(4000))
            x["vs_" + ref] = [delta(range(14)), dist[99], dist[3899]]
    for v in res.values():
        v["http_subset_ms"] = round(sum(v["by_group"][:10]), 3)
        v["long_ms"] = round(sum(v["by_group"][10:]), 3)
    return res


def live(rows, base):
    require(len(rows) == 20)
    meta = load("inputs")["rows"]
    out = {k: [] for k in POLICIES}
    for i, r in enumerate(rows):
        k = r["arm"]
        block = i // 10
        arms = POLICIES.copy()
        random.Random(427 + block).shuffle(arms)
        require(
            i == r["idx"] and block == r["block"] and k == (arms + arms[::-1])[i % 10]
        )
        start = 20 * block
        groups = r["groups"]
        require([x["idx"] for x in groups] == list(range(start, start + 20)))
        peak = 0
        bad = []
        for x in groups:
            j = x["idx"]
            _, m = check_call(k, x, meta[j])
            peak = max(peak, m)
            require(x["final"] == base[j][k]["ids"])
            require(
                x["draft"]["ids"] == base[j][k]["draft"]["ids"]
                and x["draft"]["gap"] == base[j][k]["draft"]["gap"]
            )
            bad.extend(errors(meta[j], x["final"], base[j]["cold"]["ids"]))
        pairs = r["clients"]
        require(len(pairs) == 80 and all(0 <= a < b for a, b in pairs))
        lat = sorted(b - a for a, b in pairs)
        out[k].append(
            {
                "ms": max(b for a, b in pairs),
                "p50": median(lat),
                "p95": lat[75],
                "peak": peak,
                "errors": bad,
            }
        )
    return {
        k: {
            **{
                key: round(mean(x[key] for x in runs), 3)
                for key in ("ms", "p50", "p95")
            },
            "peak": max(x["peak"] for x in runs),
            "errors": sorted({e for x in runs for e in x["errors"]}),
            "p95_runs": [round(x["p95"], 3) for x in runs],
        }
        for k, runs in out.items()
    }


def timing(rows, base):
    failures = []
    ties = []
    require(len(rows) == 56)
    for j, (r, x, t) in enumerate(zip(rows, base, load("inputs")["rows"], strict=True)):
        h = t["l"] - t["s"] if t["turn"] else 0
        validate(r["gen"], len(t["keys"]), h)
        require(r["idx"] == j and r["gen"]["ids"] == x["native"]["ids"])
        if h == 0:
            continue
        g = r["gaps"]
        require(min(map(min, g)) == x["tie"]["draft"]["gap"])
        for key, a, b, d in zip(
            t["keys"], x["cold"]["ids"], r["gen"]["ids"], g, strict=True
        ):
            require(len(d) == 32 and all(v >= 0 and math.isfinite(v) for v in d))
            if 0 in d:
                ties.append([j, key, d.index(0) + 1])
            if a != b:
                i = next(i for i in range(32) if a[i] != b[i])
                failures.append(
                    {
                        "idx": j,
                        "key": key,
                        "step": i + 1,
                        "gap": d[i],
                        "first_tie": d.index(0) + 1 if 0 in d else None,
                    }
                )
    return {"divergences": failures, "ties": ties}


def costs(base):
    out = {}
    for k in ("tie", "margin"):
        out[k] = {}
        for length in (0, 512, 2048, 4096, 8192):
            rows = [
                r[k]
                for r, t in zip(base, load("inputs")["rows"], strict=True)
                if not length or length == t["l"]
            ]
            selected = [x for x in rows if x["retry"]]
            out[k][length or "total"] = {
                "draft_ms": round(sum(x["draft"]["ms"] for x in rows), 3),
                "retry_ms": round(sum(x["retry"]["ms"] for x in selected), 3),
                "redundant_ms": round(
                    sum(
                        x["retry"]["ms"]
                        for x in selected
                        if x["retry"]["ids"] == x["draft"]["ids"]
                    ),
                    3,
                ),
                "n": len(selected),
            }
    return {k: {str(l): v for l, v in t.items()} for k, t in out.items()}


def summary():
    rows = raw("cross")
    base = raw("screen")
    return {
        "cross": cross(rows),
        "swap": swaps(raw("repair"), rows[4]),
        "swap2": swaps(raw("repair2"), rows[1]),
        "timeline": timing(raw("timeline"), base),
        "costs": costs(base),
        "engine": screen(base),
        "http": live(raw("live"), base),
        "setup_ms": {
            k: load(k)["setup_ms"]
            for k in ("cross", "repair", "repair2", "screen", "timeline", "live")
        },
    }


if __name__ == "__main__":
    (D / "summary.json").write_bytes((json.dumps(summary(), indent=2) + "\n").encode())
