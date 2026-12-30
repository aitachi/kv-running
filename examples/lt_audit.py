"""Join kernel traces with the 957b51b references. No CUDA required."""

import json
import math
import random
from pathlib import Path
from statistics import mean, median

if __package__:
    from .state_audit import MODELS, bad, describe, require
    from .state_audit import read as prior
    from .state_bound import rank_limit
else:
    from state_audit import MODELS, bad, describe, require
    from state_audit import read as prior
    from state_bound import rank_limit

D = Path(__file__).resolve().parents[1] / "results" / "kernel"


def read(n):
    return json.loads((D / (n + ".json")).read_text(encoding="utf8"))


def check(v, n, hit, steps=32):
    require(len(v["ids"]) == n and v["hit"] == hit and v["ms"] > 0 and v["peak"] > 0)
    require(all(len(row) == steps for row in v["ids"]))


def metrics(rows):
    steps = []
    for r in rows:
        key = "bare" if "bare" in r else "both"
        for a, b, path in zip(
            r["cold"]["ids"],
            r[key]["ids"],
            r.get("paths", r[key].get("path")),
            strict=True,
        ):
            first = next((j + 1 for j, (x, y) in enumerate(zip(a, b)) if x != y), 32)
            require(len(path) == first and len(a) == len(b) == 32)
            for j, f in enumerate(path):
                require(all(math.isfinite(v) and v >= 0 for v in f))
                h, e, loss, gap = f if len(f) == 4 else (f[1], f[4], f[3], f[2])
                require(loss <= 2 * e and (a[j] == b[j] or gap <= loss))
                steps.append((h, e, loss, gap))
    return {
        "steps": len(steps),
        "equal_hidden": sum(t[0] == 0 for t in steps),
        "equal_scores": sum(t[1] == 0 for t in steps),
        "max": [max(col) for col in zip(*steps)],
        "strict_ties": sum(t[3] == 0 for t in steps),
    }


def core(m):
    a = read(m)
    base = prior(m + "-std")
    rows = a["rows"]
    require(
        len(rows) == 60 and all(a[k] == base[k] for k in ("gpu", "version", "model"))
    )
    criteria = [z for ops in a["plans"].values() for z in ops.values()]
    require(all(q["slot"] is not None and q["matches"] > 0 for q in criteria))
    for j, (r, x) in enumerate(zip(rows, base["rows"], strict=True)):
        require(all(r[k] == x[k] for k in ("keys", "domain", "l", "s")))
        require(set(r["order"]) == ({"bare"} if j < 30 else {"hot", "pad", "bare"}))
        r["cold"] = x["cold"]
        if j >= 30:
            for k in ("hot", "both"):
                require(r["hot" if k == "hot" else "pad"]["ids"] == x[k]["ids"])
        for k in r["order"]:
            check(r[k], len(r["keys"]), r["l"] - r["s"])
            check(r[k]["prime"], len(r["keys"]), 0, 1)
            if k != "pad":
                require(r[k]["padrows"] == r[k]["prime"]["padrows"] == 0)
    return {
        "gpu": a["gpu"],
        "version": a["version"],
        "search": a["search_ms"],
        "choices": len(criteria),
        "old_errors": [i for r in rows[:30] for i in bad(r, "bare")],
        "padrows": sum(r["pad"]["padrows"] for r in rows[30:]),
        "lt": sum(r["bare"]["lt"] for r in rows[30:]),
        **{k: describe(rows[30:], k) for k in ("hot", "pad", "bare")},
        "vs_pad": describe(rows[30:], "bare", "pad")["delta"],
    }


def verify(m):
    src = read(m + "-verify")
    base = prior(m + "-std")["rows"]
    rows = src["rows"]
    require(
        [r["idx"] for r in rows]
        == [i for i, r in enumerate(base) if i >= 30 or bad(r, "hot")]
    )
    for r in rows:
        x = base[r["idx"]]
        require(r["cold"]["ids"] == x["cold"]["ids"])
        check(r["cold"], len(x["keys"]), 0)
        check(r["prime"], len(x["keys"]), 0, 1)
        check(r["bare"], len(x["keys"]), x["l"] - x["s"])
        require(r["bare"]["padrows"] == 0)
    return {
        "old": metrics([r for r in rows if r["idx"] < 30]),
        "new": metrics([r for r in rows if r["idx"] >= 30]),
        "scratch": max(r[k]["workspace"] for r in rows for k in ("prime", "bare")),
    }


def traffic(m, paired=False):
    x = read(m + ("-pairs" if paired else "-http"))["rows"]
    base = prior(m + "-std")["rows"]
    arrivals = [t / 10 for t in read("arrivals")]
    expected = ["hot", "pad", "bare", "bare", "pad", "hot"]
    if paired:
        pairs = [["hot", "bare"], ["bare", "hot"]] * 6
        random.Random(9014).shuffle(pairs)
        expected = [k for pair in pairs for k in pair]
    require([r["arm"] for r in x] == expected)
    result = {}
    for k in dict.fromkeys(expected):
        runs = []
        for r in x:
            if r["arm"] != k:
                continue
            clients = r["clients"]
            total = max(b for _, b in clients)
            lat = sorted(b - a for a, b in clients)
            require(len(lat) == 84 and min(lat) > 0)
            require(
                [g["idx"] for g in r["groups"]]
                == [i for i in range(30, 60) if len(base[i]["keys"]) == 4]
            )
            errors = 0
            for g in r["groups"]:
                b = base[g["idx"]]
                check(g["gen"], 4, b["l"] - b["s"])
                check(g["prime"], 4, 0, 1)
                require(g["final"] == g["gen"]["ids"])
                errors += sum(
                    u != v for u, v in zip(g["final"], b["cold"]["ids"], strict=True)
                )
            runs.append(
                {
                    "errors": errors,
                    "ms": total,
                    "p50": median(lat),
                    "p95": lat[math.ceil(len(lat) * 0.95) - 1],
                    "concurrency": max(
                        sum(a <= s < b for a, b in clients) for s, _ in clients
                    ),
                    "lag": max(
                        a - t for (a, _), t in zip(clients, arrivals, strict=True)
                    ),
                    "workspace": max(
                        g[t]["workspace"] for g in r["groups"] for t in ("prime", "gen")
                    ),
                    "peak": max(
                        g[t]["peak"] for g in r["groups"] for t in ("prime", "gen")
                    ),
                }
            )
        result[k] = {
            "runs": runs,
            **{
                key: round(mean(v[key] for v in runs), 3)
                for key in ("ms", "p50", "p95", "peak")
            },
        }
    result["relative"] = {
        t: round(100 * (result["bare"][t] / result["hot"][t] - 1), 2)
        for t in ("ms", "p50", "p95")
    }
    if paired:
        for t in ["ms", "p50", "p95"]:
            arms = list(zip(result["hot"]["runs"], result["bare"]["runs"], strict=True))

            def delta(sample, t=t):
                return 100 * (
                    sum(b[t] for a, b in sample) / sum(a[t] for a, b in sample) - 1
                )

            rng = random.Random(247)
            vals = sorted(delta(rng.choices(arms, k=len(arms))) for _ in range(10000))
            result[t + "_paired"] = [
                round(delta(arms), 2),
                round(vals[249], 2),
                round(vals[9749], 2),
                sum(b[t] < a[t] for a, b in arms),
            ]
    return result


def rank(m):
    x = read(m + "-rank")
    rows = x["rows"]
    require(len(rows) == 179 and len({j for r in rows for j in r["keys"]}) == 716)
    scores = []
    for r in rows:
        for k in ("bare", "hot", "cold"):
            check(r[k], 4, 0 if k == "cold" else r["l"] - r["s"])
        check(r["prime"], 4, 0, 1)
        require(r["bare"]["padrows"] == r["prime"]["padrows"] == 0)
        scores.append(max(max(t[:3]) for path in r["paths"] for t in path))
    bound = rank_limit(scores[:119], 0.01)
    require(bound == x["threshold"])
    out = {"limit": bound, "exceed": sum(t > bound for t in scores[119:])}
    for key, rs in [("cal", rows[:119]), ("test", rows[119:])]:
        out[key] = {
            **metrics(rs),
            "hot": sum(len(bad(r, "hot")) for r in rs),
            "bare": sum(len(bad(r, "bare")) for r in rs),
            "hot_batches": sum(bool(bad(r, "hot")) for r in rs),
            "bare_batches": sum(bool(bad(r, "bare")) for r in rs),
            "reject": sum(
                min(t[3] for path in r["paths"] for t in path) <= bound for r in rs
            ),
            "long": sum(r["l"] == 2048 for r in rs),
        }
    return out


def failures(rows, arms):
    result = []
    for i, r in enumerate(rows):
        for k in arms:
            for j, (a, b) in enumerate(zip(r["cold"]["ids"], r[k]["ids"], strict=True)):
                if a == b:
                    continue
                t = next(
                    idx for idx, (u, v) in enumerate(zip(a, b, strict=True)) if u != v
                )
                path = r[k]["path"][j]
                require(len(path) == t + 1)
                result.append(
                    {
                        "batch": i,
                        "key": r["keys"][j],
                        "length": r["l"],
                        "arm": k,
                        "step": t + 1,
                        "cold_id": a[t],
                        "other_id": b[t],
                        "hidden_inf": path[t][1],
                        "gap": path[t][2],
                        "loss": path[t][3],
                        "logit_inf": path[t][4],
                    }
                )
    return result


def large(m):
    a = read(m)
    rows = a["rows"]
    require(
        len(rows) == 30
        and all(set(r["order"]) == {"hot", "cold", "both"} for r in rows)
    )
    for x, r in zip(prior("7b-std")["rows"][30:], rows, strict=True):
        require(all(x[k] == r[k] for k in ("keys", "domain", "l", "s")))
        for k in r["order"]:
            if k != "cold":
                check(r[k]["prime"], len(r["keys"]), 0, 1)
            check(r[k], len(r["keys"]), 0 if k == "cold" else r["l"] - r["s"])
    raw = [{**r, "both": r["hot"]} for r in rows]
    return {
        **{
            k: a[k]
            for k in (
                "version",
                "model",
                "gpu",
                "layers",
                "quantization",
                "offload_gib",
                "setup_ms",
            )
        },
        "choices": sum(
            v[0] != int(shape.split("/")[1])
            for shape, u in a["plans"].items()
            for v in u.values()
        ),
        "failures": failures(rows, ("hot", "both")),
        "raw": metrics(raw),
        "aligned": metrics(rows),
        **{k: describe(rows, k) for k in ("hot", "cold", "both")},
    }


def lanes():
    base = read("awq14")["rows"]
    selected = [2, 5, 9, 10, 19, 20]
    rows = read("lane")["rows"]
    require(all(i in selected for i, r in enumerate(base) if bad(r, "hot")))
    for r, i in zip(rows, selected, strict=True):
        old = base[i]
        require(all(r[t] == old[t] for t in ("keys", "l", "s", "domain")))
        require(r["cold"]["ids"] == old["cold"]["ids"])
        require(r["cold"]["patches"] == 0)
        r["hot"] = old["hot"]
        for k in ("compact", "lanes"):
            check(r[k], 4, r["l"] - r["s"])
            check(r[k]["prime"], 4, 0, 1)
            require(r[k]["patches"] == r[k]["prime"]["patches"] == 192)
    return {
        k: {**describe(rows, k), "path": metrics([{**r, "both": r[k]} for r in rows])}
        for k in ("hot", "compact", "lanes")
    }


def wide14():
    rows = read("wide")["rows"]
    old = read("awq14")["rows"]
    require(len(rows) == 30)
    arms = ["hot", "compact", "lanes"]
    for r, b in zip(rows, old, strict=True):
        require(len(r["order"]) == 4 and set(r["order"]) == {"cold", *arms})
        require(all(r[t] == b[t] for t in ("l", "s", "keys", "domain")))
        require(all(r[t]["ids"] == b[t]["ids"] for t in ("cold", "hot")))
        for k in r["order"]:
            n = len(r["keys"])
            patches = 192 if k in ("lanes", "compact") else 0
            check(r[k], n, 0 if k == "cold" else r["l"] - r["s"])
            require(r[k]["patches"] == patches)
            if k != "cold":
                check(r[k]["prime"], n, 0, 1)
                require(r[k]["prime"]["patches"] == patches)
    out = {"failures": failures(rows, arms)}
    for k in arms:
        out[k] = {
            **describe(rows, k),
            "path": metrics([{**r, "both": r[k]} for r in rows]),
            "outside": [
                v
                for i, r in enumerate(rows)
                if i not in (2, 5, 9, 10, 19, 20)
                for v in bad(r, k)
            ],
        }
    out["vs_compact"] = describe(rows, "lanes", "compact")["delta"]
    return out


def trace14():
    base = read("awq14")["rows"]
    traces = read("trace14")["rows"]
    require([r["idx"] for r in traces] == [2, 5, 9, 10, 19, 20])
    out = []
    for r in traces:
        b = base[r["idx"]]
        require(r["keys"] == b["keys"] and len(r["cold"]) >= 16)
        info = {"idx": r["idx"], "length": b["l"]}
        for phase, arm in [("cold", "cold"), ("read", "hot")]:
            info[phase + "_reproduced"] = r["ids"][phase] == [
                u[0] for u in b[arm]["ids"]
            ]
        for phase in ["write", "read"]:
            require(list(r["cold"]) == list(r[phase]))
            for vals in r[phase].values():
                require(len(vals) == 4)
                for n, d, last in vals:
                    require(
                        math.isfinite(d)
                        and d >= 0
                        and n >= last >= 0
                        and (d == 0) == (n == 0)
                    )
            info[phase] = [
                next(
                    (name for name, vals in r[phase].items() if vals[lane][0] > 0), None
                )
                for lane in range(4)
            ]
        out.append(info)
    return out


def audit():
    data = {}
    for m in MODELS:
        data[m] = {**core(m), "verify": verify(m), "http": traffic(m)}
        data[m]["rank"] = rank(m)
        data[m]["pairs"] = traffic(m, True)
    require(
        [x["keys"] for x in read("q05-rank")["rows"]]
        == [x["keys"] for x in read("7b-rank")["rows"]]
        == [x["keys"] for x in read("smol-rank")["rows"]]
    )
    for k in ("awq14", "awq32"):
        data[k] = large(k)
    data["lane"] = lanes()
    data["trace14"] = trace14()
    data["wide"] = wide14()
    return data


if __name__ == "__main__":
    (D / "summary.json").write_text(
        json.dumps(audit(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
