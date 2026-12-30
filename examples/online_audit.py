"""Recompute every alarm, first divergence, batch risk and paired cost."""

import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results"
D = ROOT / "online"


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def check(ok):
    if not ok:
        raise ValueError("online trace integrity failure")


def first(a, b):
    check(len(a) == len(b) == 32)
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)


def score(row):
    w = row["watch"]
    diffs = [first(a, b) for a, b in zip(row["cold"]["ids"], w["ids"])]
    vals = [g[j] for g, j in zip(w["gaps"], diffs) if j is not None]
    return max(vals, default=0), len(vals)


def interval(a, b):
    def delta(x):
        u, v = map(sum, zip(*x))
        return 100 * (u / v - 1)

    r = random.Random(711)
    pairs = list(zip(a, b))
    xs = sorted(delta(r.choices(pairs, k=len(pairs))) for _ in range(2000))
    return [round(t, 3) for t in [delta(pairs), xs[49], xs[1949]]]


def validate(r, budget):
    w = r["watch"]
    check(r["budget"] == budget)
    check(
        len(w["gaps"]) == r["b"]
        and all(
            len(g) == 32 and all(math.isfinite(x) and x >= 0 for x in g)
            for g in w["gaps"]
        )
    )
    check(w["alarm"] == [min(g) <= budget for g in w["gaps"]])
    check(bool(w["retry"]) == (r["i"] >= 49 and any(w["alarm"])))
    if w["retry"]:
        check(w["retry"]["hit"] == 0 and len(w["retry"]["ids"]) == r["b"])
    check(w["total_ms"] >= w["ms"] + (w["retry"] or {}).get("ms", 0))


def frontier(rows, test):
    """Nested budgets use only retries actually executed by the full gate."""
    scores = []
    for r in rows:
        gaps = r["watch"]["gaps"]
        scores.append(min(map(min, gaps)) if score(r)[1] else -1.0)
    scores.sort(reverse=True)
    policies = []
    for rank in (1, 2, 3, 5, 10):
        t = scores[rank - 1]
        total = 0.0
        errors = []
        false = called = miss = 0
        for r in test:
            w = r["watch"]
            pred = min(map(min, w["gaps"])) <= t
            retry = w["retry"]
            check(not pred or retry is not None)
            total += w["total_ms"] - (retry["ms"] if retry and not pred else 0)
            output = retry if pred else w
            called += int(pred)
            false += int(pred and score(r)[1] == 0)
            miss += int(not pred and score(r)[1] > 0)
            errors.extend(
                q
                for q, x, y in zip(r["keys"], output["ids"], r["cold"]["ids"])
                if x != y
            )
        policies.append(
            {
                "rank": rank,
                "threshold": t,
                "bound": rank / 50,
                "calls": called,
                "false": false,
                "miss_batches": miss,
                "bad": errors,
                "replay_ms": round(total, 2),
            }
        )
    return policies


def routing(cal, test, budget):
    # Fixed after calibration, no test answer or test latency used to route.
    arms = {}
    for l in sorted({x["l"] for x in test}):
        matches = [x for x in cal if x["l"] == l] or cal
        cold = sum(x["cold"]["ms"] for x in matches)
        cost = sum(
            x["watch"]["total_ms"]
            + x["cold"]["ms"] * int(min(map(min, x["watch"]["gaps"])) <= budget)
            for x in matches
        )
        arms[str(l)] = "cold" if cold <= cost else "gate"
    selected = [x[arms[str(x["l"])]] for x in test]
    return {
        "arms": arms,
        "direct": sum(arms[str(x["l"])] == "cold" for x in test),
        "ms": round(sum(x["ms"] for x in selected), 2),
        "delta": interval([x["ms"] for x in selected], [x["hot"]["ms"] for x in test]),
        "bad": [
            k
            for x, y in zip(test, selected)
            for k, z, w in zip(x["keys"], x["cold"]["ids"], y["ids"])
            if z != w
        ],
        "peak": round(max(x["mib"] for x in selected), 2),
    }


def evaluate(model):
    runs = [read(D / f"{model}-{mode}.json") for mode in ["std", "bi", "wide"]]
    check([r["mode"] for r in runs] == ["std", "bi", "wide"])
    for k in ["model", "version", "gpu"]:
        check(len({r[k] for r in runs}) == 1)
    a, bi, wide = [r["batches"] for r in runs]
    check([len(a), len(bi), len(wide)] == [120, 71, 71])
    keys = [k for r in a for k in r["keys"]]
    check(len(set(keys)) == len(keys) == 456)
    budget = 0
    cal = 0
    for i, r in enumerate(a):
        check(r["i"] == i and len(r["keys"]) == r["b"])
        validate(r, budget)
        if i < 49:
            v, n = score(r)
            budget = max(budget, v)
            cal += n
    test = a[49:]
    controls = {"zero": 0, "fixed": 1 / 64, "calibrated": budget, "double": budget * 2}
    res = {
        "budget": budget,
        "cal_errors": cal,
        "profile_ms": runs[0]["profile_ms"],
        "cost": {},
        "gates": {},
    }
    for x, y, z in zip(test, bi, wide):
        for k in ["keys", "l", "b", "i", "s"]:
            check(x[k] == y[k] == z[k])
        for row in [x, y, z]:
            for k in row["order"]:
                item = row[k]
                check(
                    len(item["ids"]) == x["b"]
                    and item["hit"] == (0 if k == "cold" else x["l"] - x["s"])
                )
                check(item["ms"] > 0 and item["mib"] > 0)
        w = x["watch"]
        x["gate"] = {
            **(w["retry"] or w),
            "ms": w["total_ms"],
            "mib": max(w["mib"], (w["retry"] or {}).get("mib", 0)),
            "prime": w["prime"],
        }
        x.update(bi=y["hot"], bi_cold=y["cold"], wide=z["hot"], wide_cold=z["cold"])

    def different(x, k, ref="cold"):
        return [
            q
            for q, y, z in zip(x["keys"], x[k]["ids"], x[ref]["ids"])
            if first(y, z) is not None
        ]

    for mode in (
        "cold",
        "hot",
        "watch",
        "adaptive",
        "gate",
        "bi",
        "bi_cold",
        "wide",
        "wide_cold",
    ):
        bad = [k for x in test for k in different(x, mode)]
        times = [x[mode]["ms"] for x in test]
        res["cost"][mode] = {
            "bad": bad,
            "ms": round(sum(times), 2),
            "prime": round(sum((x[mode]["prime"] or {}).get("ms", 0) for x in test), 2),
            "peak": round(max(x[mode]["mib"] for x in test), 2),
            "delta": interval(times, [x["hot"]["ms"] for x in test]),
            "p95": round(sorted(times)[67], 3),
            "within": sum(len(different(x, mode, mode + "_cold")) for x in test)
            if mode in ["bi", "wide"]
            else len(bad),
        }
    for label, t in controls.items():
        flags = [any(min(g) <= t for g in x["watch"]["gaps"]) for x in test]
        diffs = [different(x, "watch") for x in test]
        res["gates"][label] = {
            "t": t,
            "triggers": sum(flags),
            "false": sum(f and not d for f, d in zip(flags, diffs)),
            "miss": sum(not f and bool(d) for f, d in zip(flags, diffs)),
            "late": sum(f and score(x)[0] > t for f, x in zip(flags, test)),
        }
    res["monitor_drift"] = sum(len(different(x, "watch", "hot")) for x in test)
    res["retry_drift"] = sum(
        len(different(x, "gate")) for x in test if x["watch"]["retry"]
    )
    res["frontier"] = frontier(a[:49], test)
    res["paired"] = interval(
        [x["gate"]["ms"] for x in test], [x["wide"]["ms"] for x in test]
    )
    res["retries"] = sum(x["watch"]["retry"] is not None for x in test)
    res["cal_batches"] = sum(score(x)[1] > 0 for x in a[:49])
    res["introduced"] = sorted(
        set(res["cost"]["gate"]["bad"]) - set(res["cost"]["hot"]["bad"])
    )
    res["routing"] = routing(a[:49], test, budget)
    return res


def analyze():
    result = {m: evaluate(m) for m in ("7b", "q05", "smol")}
    rows = read(D / "targeted.json")["batches"]
    check(len(rows) == 2)
    old = read(ROOT / "operator/7b-std.json")["batches"]
    result["targets"] = []
    for row, index, k in zip(rows, [7, 15], [450, 937]):
        validate(row, result["7b"]["budget"])
        check(row["keys"] == old[index]["keys"])
        j = row["keys"].index(k)
        ref = old[index]["cold"]["ids"][j]
        w = row["watch"]
        result["targets"].append(
            {
                "key": k,
                "repeat": {
                    a: row[a]["ids"] == old[index][a]["ids"]
                    for a in ("cold", "hot", "adaptive")
                },
                "first": {
                    a: (
                        first(row[a]["ids"][j], ref) + 1
                        if row[a]["ids"][j] != ref
                        else 0
                    )
                    for a in ("hot", "adaptive", "watch")
                },
                "fired": bool(w["retry"]),
                "exact": (w["retry"] or w)["ids"][j] == ref,
            }
        )
    again = read(D / "smol-rank.json")["batches"]
    prev = read(D / "smol-std.json")["batches"][49:]
    check(len(again) == len(prev) == 71)
    t = result["smol"]["frontier"][0]["threshold"]
    bad = []
    for x, y in zip(again, prev):
        check(
            x["keys"] == y["keys"]
            and x["cold"]["ids"] == y["cold"]["ids"]
            and x["hot"]["ids"] == y["hot"]["ids"]
        )
        validate(x, t)
        w = x["watch"]
        output = (w["retry"] or w)["ids"]
        bad.extend(k for k, u, v in zip(x["keys"], output, x["cold"]["ids"]) if u != v)
    times = [x["watch"]["total_ms"] for x in again]
    hot = [x["hot"]["ms"] for x in again]
    result["confirmation"] = {
        "t": t,
        "bad": bad,
        "retries": sum(bool(x["watch"]["retry"]) for x in again),
        "hot_ms": round(sum(hot), 3),
        "gate_ms": round(sum(times), 3),
        "delta": interval(times, hot),
    }
    return result


if __name__ == "__main__":
    (D / "summary.json").write_text(
        json.dumps(analyze(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
