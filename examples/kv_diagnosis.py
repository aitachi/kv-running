"""Rebuild every diagnostic from integer sequences and pre-divergence traces."""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results"
OUT = ROOT / "probe"


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf8"))


def require(ok):
    if not ok:
        raise ValueError("probe trace failed validation")


def first(x, y):
    require(len(x) == len(y) > 0)
    return next((i + 1 for i, (a, b) in enumerate(zip(x, y)) if a != b), 0)


def alarm(ids, second, gaps, tau, policy):
    if policy not in ("fixed", "direction", "tie"):
        raise ValueError("unknown policy")
    require(len(ids) == len(second) == len(gaps) > 0)
    for a, b, g in zip(ids, second, gaps):
        require(a != b and 0 <= g < math.inf and (g > 0 or a < b))
    if policy == "tie":
        return min(gaps) == 0
    if policy == "fixed":
        return min(gaps) <= tau
    return any(g < tau or (g == tau and a > b) for a, b, g in zip(ids, second, gaps))


def cases():
    data = read("probe/probe")["cases"]
    prev = read("shape/natural")["windows"]
    require(len(data) == 2)
    results = []
    for c, (w, i, j) in zip(data, [(0, 3, 1), (2, 1, 5)]):
        original = prev[w]
        b = c["b"]
        require(
            c["keys"] == original["keys"][i * b : (i + 1) * b]
            and c["lane"] == j
            and c["prefix"] == original["prefix"]
        )
        cold = c["cold"][j]
        require(cold == original["source"][i]["cold"]["ids"][j][:32])
        arms = (
            "hot",
            "repeat",
            "sham",
            "prime",
            "key",
            "value",
            "low",
            "high",
            "all",
            "near",
            "short",
        )
        require(len(c["trials"]) == 2 * len(arms))
        z = {}
        for arm in arms:
            r, t = sorted(
                (x for x in c["trials"] if x["arm"] == arm), key=lambda v: v["rep"]
            )
            require(
                (r["rep"], t["rep"]) == (0, 1)
                and all(t[k] == r[k] for k in r if k != "rep")
            )
            require(
                r["hit"]
                == {"short": 64, "near": c["l"] - 64, "repeat": 0}.get(arm, c["prefix"])
            )
            y = r["ids"][j]
            if arm == "hot":
                require(y == original["source"][i]["draft"]["ids"][j][:32])
            flip = first(y, cold)
            require(flip == r["first"] and len(r["step"]) == (flip or 32))
            require(len(r["layer"]) == 28 and all(len(v) == 8 for v in r["layer"]))
            for k, (g, h, m, o, regret) in enumerate(r["step"]):
                require(0 <= o <= 2 * m and g >= 0 and h >= 0 and regret <= 0)
                if y[k] != cold[k]:
                    require(o >= g and o >= h and (o != g or cold[k] > y[k]))
                else:
                    require(regret == 0)
            if flip:
                a, b0, x1, x2, y1, y2 = r["pair"]
                require(a == cold[flip - 1] and b0 == y[flip - 1])
                require(x1 > x2 or (x1 == x2 and a < b0))
                require(y1 < y2 or (y1 == y2 and a > b0))

            def layer(col, r=r):
                return next((i + 1 for i, x in enumerate(r["layer"]) if x[col] != 0), 0)

            z[arm] = {
                "flip": flip,
                "first_layer": [layer(q) for q in (0, 2, 4, 6)],
                "equal_scores": sum(step[2] == 0 for step in r["step"]),
                "strict_safe": sum(step[0] > step[3] for step in r["step"]),
                "steps": len(r["step"]),
                "pair": r.get("pair"),
            }
        require(
            z["repeat"]["equal_scores"] == 32 and z["all"]["first_layer"] == [0] * 4
        )
        results.append(z)
    return results


def boundary(model):
    d = read("probe/" + model)
    prior = set()
    for a in ("normal", "sparse", "fresh"):
        raw = read("risk/" + model + "-" + a)
        require(d["model"] == raw["model"] and d["version"] == raw["version"])
        for w in raw["tests"] + raw["cal"]:
            prior.update(w["keys"])
    keys = [k for w in d["batches"] for k in w["keys"]]
    require(len(keys) == len(set(keys)) == 80 and not prior.intersection(keys))
    require(
        not set(keys).intersection(
            {k for w in read("shape/natural")["windows"] for k in w["keys"]}
        )
    )
    grid = [
        (4, 512, 32, 4),
        (4, 2048, 64, 8),
        (4, 4096, 64, 6),
        (2, 6144 if model == "smol" else 8192, 64, 4),
    ]
    require(
        [(w["b"], w["l"], w["n"]) for w in d["batches"]]
        == [(b, l, n) for b, l, n, t in grid for _ in range(t)]
    )
    obs = []
    for w in d["batches"]:
        require(sorted(w["order"]) == [0, 256, 320, 384])
        for s in w["order"]:
            r = w[str(s)]
            require(r["hit"] == (w["l"] - s if s else 0) and r["ms"] > 0)
            require(
                all(
                    len(r[a]) == w["b"] and all(len(y) == w["n"] for y in r[a])
                    for a in ("ids", "gap", "second")
                )
            )
        for j, k in enumerate(w["keys"]):
            row = {"key": k, "length": w["l"]}
            for s in ("256", "320", "384"):
                r = w[s]
                row[s] = {"first": first(w["0"]["ids"][j], r["ids"][j])}
                for policy in ("tie", "direction", "fixed"):
                    row[s][policy] = alarm(
                        r["ids"][j], r["second"][j], r["gap"][j], 1 / 64, policy
                    )
                    f = row[s]["first"]
                    if f:
                        row[s][policy + "_timely"] = alarm(
                            r["ids"][j][:f],
                            r["second"][j][:f],
                            r["gap"][j][:f],
                            1 / 64,
                            policy,
                        )
                require(row[s]["tie"] <= row[s]["direction"] <= row[s]["fixed"])
            obs.append(row)
    out = {}
    for l in [0] + [x[1] for x in grid]:
        items = [r for r in obs if not l or r["length"] == l]
        z = {}
        for s in ("256", "320", "384"):
            v = [r[s] for r in items]
            bad = [x["key"] for x in items if x[s]["first"]]
            z[s] = {"n": len(v), "diff": len(bad), "bad": bad}
            for p in ("fixed", "direction", "tie"):
                z[s][p] = {
                    "timely": sum(x.get(p + "_timely", False) for x in v),
                    "tp": sum(x[p] and bool(x["first"]) for x in v),
                    "fp": sum(x[p] and not x["first"] for x in v),
                    "fn": sum(not x[p] and bool(x["first"]) for x in v),
                }
        z["sensitive"] = sum(
            len({bool(x[s]["first"]) for s in ("256", "320", "384")}) > 1 for x in items
        )
        out[str(l)] = z
    return out


def attention():
    d = read("probe/attention")["cases"]
    p = read("probe/probe")["cases"]
    require(len(d) == 2)
    results = []
    for c, base in zip(d, p):
        require(all(c[k] == base[k] for k in ("b", "l", "lane", "prefix")))
        j = c["lane"]
        ref = c["trials"][0]
        require(ref["arm"] == "cold" and ref["ids"] == base["cold"])
        row = {}
        for a in ("hot", "extra64", "extra128", "fullwidth", "force_one", "force_all"):
            x, y = [v for v in c["trials"] if v["arm"] == a]
            require(
                x["ids"] == y["ids"]
                and x["layer"] == y["layer"]
                and len(x["layer"]) == 28
            )
            if a == "hot":
                require(
                    x["ids"]
                    == next(t["ids"] for t in base["trials"] if t["arm"] == "hot")
                )
            stats = x["layer"]
            row[a] = {
                "flip": first(ref["ids"][j], x["ids"][j]),
                "layer1": stats[0],
                "first_nonzero": [
                    next((i + 1 for i, l in enumerate(stats) if l[k][0]), 0)
                    for k in ["q", "k", "v", "out"]
                ],
            }
        results.append(row)
    return results


def analyze():
    return {
        "cases": cases(),
        "attention": attention(),
        "boundary": {m: boundary(m) for m in ("7b", "q05", "smol")},
    }


if __name__ == "__main__":
    (OUT / "summary.json").write_text(
        json.dumps(analyze(), indent=2) + "\n", encoding="utf8"
    )
