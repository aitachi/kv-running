"""Audit teacher-prefix diagnostics separately from held-out serving calls."""

import json
import math
import random
from pathlib import Path

if __package__:
    from .state_bound import budget, rank_limit
else:
    from state_bound import budget, rank_limit

D = Path(__file__).resolve().parents[1] / "results" / "state"
MODELS = ["7b", "q05", "smol"]


def read(name):
    return json.loads((D / (name + ".json")).read_text(encoding="utf8"))


def require(x):
    if not x:
        raise ValueError("invalid study trace")


def bad(r, k, base="cold"):
    return [
        v
        for v, x, y in zip(r["keys"], r[k]["ids"], r[base]["ids"], strict=True)
        if x != y
    ]


def check_run(x, n, hit, steps=32):
    require(
        x["hit"] == hit
        and x["ms"] > 0
        and x["peak"] > 0
        and len(x["ids"]) == n
        and all(len(t) == steps for t in x["ids"])
    )


def diagnose(m, rows):
    old = read("../decision/" + m + "-std")["rows"]
    out = {}
    for r, o in zip(rows, old, strict=True):
        require(r["keys"] == o["keys"] and r["l"] == o["l"] and r["s"] == o["s"])
        for k in ("cold", "hot"):
            require(o[k]["ids"] == r[k]["ids"])
    for k in ("hot", "both"):
        failures = []
        samples = []
        equal = 0
        safe = 0
        for r in rows:
            for key, h, c, path in zip(
                r["keys"], r[k]["ids"], r["cold"]["ids"], r[k]["path"], strict=True
            ):
                t = next((i + 1 for i, (a, b) in enumerate(zip(h, c)) if a != b), 32)
                require(len(path) == t)
                for j, (norm, inf, gap, loss, err) in enumerate(path):
                    require(
                        all(
                            math.isfinite(x) and x >= 0
                            for x in (norm, inf, gap, loss, err)
                        )
                    )
                    require(inf <= norm + 1e-7 and loss <= 2 * err + 1e-9)
                    if h[j] != c[j]:
                        require(gap <= loss)
                    if norm == 0:
                        require(err == 0)
                    equal += int(not norm)
                    safe += int(gap > loss)
                samples.extend(path)
                if h != c:
                    failures.append(
                        {
                            "id": key,
                            "step": t,
                            "hot": h[t - 1],
                            "cold": c[t - 1],
                            "metrics": path[-1],
                        }
                    )
        out[k] = {
            "steps": len(samples),
            "equal": equal,
            "strict": safe,
            "maxima": [max(col) for col in zip(*samples)],
            "failures": failures,
        }
    subset = [r for r in rows if "read" in r]
    require(all(("read" in r) == bool(bad(r, "hot") or bad(r, "both")) for r in rows))
    out["targeted"] = {
        "batches": len(subset),
        "requests": sum(len(r["keys"]) for r in subset),
    }
    for k in ["hot", "read", "write", "both"]:
        out["targeted"][k] = [i for r in subset for i in bad(r, k)]
    out["cases"] = []
    for f in out["hot"]["failures"]:
        r = next(r for r in rows if f["id"] in r["keys"])
        lane = r["keys"].index(f["id"])
        path = r["both"]["path"][lane]
        out["cases"].append(
            {
                **f,
                "after": path[f["step"] - 1] if len(path) >= f["step"] else None,
                "fixed_by": [
                    k for k in ["read", "write", "both"] if f["id"] not in bad(r, k)
                ],
            }
        )
    return out


def time_ci(rows, k, base="hot"):
    rng = random.Random(247)

    def ratio(rs):
        return 100 * (sum(r[k]["ms"] for r in rs) / sum(r[base]["ms"] for r in rs) - 1)

    vals = sorted(ratio(rng.choices(rows, k=len(rows))) for _ in range(2000))
    return [round(y, 2) for y in (ratio(rows), vals[49], vals[1949])]


def describe(rows, k, base="hot"):
    errors = [i for r in rows for i in bad(r, k)]
    orig = [i for r in rows for i in bad(r, base)]
    return {
        "n": len(errors),
        "errors": errors,
        "fixed": sorted(set(orig) - set(errors)),
        "added": sorted(set(errors) - set(orig)),
        "ms": round(sum(x[k]["ms"] for x in rows), 3),
        "delta": time_ci(rows, k, base),
        "prime": round(sum((r[k]["prime"] or {}).get("ms", 0) for r in rows), 3),
        "peak": round(max(r[k]["peak"] for r in rows), 3),
        "domain": {
            q: sum(len(bad(x, k)) for x in rows if x["domain"] == q)
            for q in ("math", "reading", "python")
        },
        "length": {
            str(l): sum(len(bad(x, k)) for x in rows if x["l"] == l)
            for l in sorted({x["l"] for x in rows})
        },
    }


def extension(m, a, rows, diag, kind="share"):
    sh = read(m + "-" + kind)
    cert = read(m + "-cert")
    for u in (sh, cert):
        require(
            all(a[k] == u[k] for k in ("version", "model", "gpu"))
            and len(u["rows"]) == 30
        )
    require(a["plans"] == cert["plans"])
    shared = sh["rows"]
    layers = len(next(iter(a["plans"].values()))["qkv"])
    states = []
    block_errors = [0] * layers
    totals = []
    for r, t, u in zip(rows, shared, cert["rows"], strict=True):
        require(all(t[k] == u[k] == r[k] for k in ("keys", "domain", "l", "s")))
        n = len(r["keys"])
        h = r["l"] - r["s"]
        t["cold"] = r["cold"]
        require(set(t["order"]) == {"hot", "common", "common_fix"})
        for k in t["order"]:
            check_run(t[k], n, h)
            check_run(t[k]["prime"], n if k == "hot" else 1, 0, 1)
        for k in ("cold", "both"):
            check_run(u[k], n, h if k == "both" else 0)
            require(u[k]["ids"] == r[k]["ids"])
        require(len(u["blocks"]) == layers)
        for i, b in enumerate(u["blocks"]):
            require(len(b) == 2 and all(len(f) == n for f in b))
            block_errors[i] += sum(bool(x or y) for x, y in zip(*b))
        for key, c, d, path in zip(
            u["keys"],
            u["cold"]["ids"],
            u["both"]["ids"],
            u["both"]["path"],
            strict=True,
        ):
            require(
                len(path)
                == next((j + 1 for j, (x, y) in enumerate(zip(c, d)) if x != y), 32)
            )
            for j, (norm, inf, gap, loss, err) in enumerate(path):
                require(
                    all(
                        math.isfinite(x) and x >= 0 for x in (norm, inf, gap, loss, err)
                    )
                )
                require(loss <= 2 * err and (c[j] == d[j] or loss >= gap))
            states.extend(path)
        totals.append(
            [max(f[k] for path in u["both"]["path"] for f in path) for k in (1, 3, 4)]
        )
        require(
            min(f[2] for path in u["both"]["path"] for f in path) == r["gate"]["gap"]
        )
    head = cert["head"]
    lim = budget(head["d"], head["cap"], reduction=True)
    limits = []
    for k in (1, 3, 4):
        values = [
            max(s[k] for p in row["both"]["path"] for s in p) for row in a["rows"][:30]
        ]
        limits.append(rank_limit(values, 0.05))
    require(limits[1] == a["radius"])
    out = {
        "layers": layers,
        "head": head,
        "dtype": cert["rows"][0]["dtype"],
        "budget": lim,
        "maxima": [max(vals) for vals in zip(*states)],
        "checked": len(states),
        "hidden_equal": sum(f[0] == 0 for f in states),
        "scores_equal": sum(f[4] == 0 for f in states),
        "exact_block_errors": block_errors,
        "limits": limits,
        "exceed": [sum(f[j] > r for f in totals) for j, r in enumerate(limits)],
        "strict_accept": sum(f[2] > a["radius"] for f in states),
        "contract_accept": sum(f[2] > lim for f in states),
    }
    extra = 0
    for r in shared:
        x, y = r["common"], r["common_fix"]
        require(x["actual_hits"] == y["actual_hits"])
        require(
            len(y["actual_hits"]) == len(r["keys"])
            and all(y["hit"] <= h < r["l"] and h % 64 == 0 for h in y["actual_hits"])
        )
        extra += sum(h - y["hit"] for h in y["actual_hits"])
    aux = {"setup": sh["setup_ms"], "extra": extra}
    for k in ("hot", "common", "common_fix"):
        z = describe(shared, k)

        def elapsed(r, key):
            return r[key]["ms"] + r[key]["prime"]["ms"]

        z["total_change"] = round(
            100
            * (
                sum(elapsed(r, k) for r in shared)
                / sum(elapsed(r, "hot") for r in shared)
                - 1
            ),
            2,
        )
        z["peak_all"] = round(
            max(max(r[k]["peak"], r[k]["prime"]["peak"]) for r in shared), 3
        )
        aux[k] = z
    return {"verification": out, "share": aux}


def analyze_model(m):
    a = read(m + "-std")
    b = read(m + "-bi")
    require(all(a[k] == b[k] for k in ("version", "model", "gpu")))
    require(len(a["rows"]) == 60 and len(b["rows"]) == 30)
    require(len({k for r in a["rows"] for k in r["keys"]}) == 192)
    for u in (a, b):
        for r in u["rows"]:
            n = len(r["keys"])
            for k in set(r) & {"hot", "cold", "read", "write", "both", "gate"}:
                h = r["l"] - r["s"] if k != "cold" else 0
                check_run(r[k], n, h)
                if h:
                    check_run(r[k]["prime"], n, 0, 1)
                if k in ("both", "gate"):
                    for part, count in (
                        (r[k], n * r["s"]),
                        (r[k]["prime"], n * (h + 1)),
                    ):
                        plan = a["plans"][str(n * r["l"]) + "/" + str(count)]
                        require(
                            part["patches"]
                            == sum(t != count for vv in plan.values() for t in vv)
                        )
    diag = diagnose(m, a["rows"][:30])
    require(diag["both"]["maxima"][3] == a["radius"])
    rows = a["rows"][30:]
    acts = false = miss = 0
    for r, z in zip(rows, b["rows"], strict=True):
        require(all(z[k] == r[k] for k in ("keys", "domain", "l", "s")))
        require(set(r["order"]) == {"hot", "cold", "both", "gate"})
        r["bi"] = z["hot"]
        r["bicold"] = z["cold"]
        g = r["gate"]
        require(g["ids"] == r["both"]["ids"])
        retry = g.get("retry")
        require(bool(retry) == (g["gap"] <= a["radius"]))
        if retry:
            check_run(retry, len(r["keys"]), 0)
            acts += 1
            false += int(not bad(r, "both"))
        else:
            miss += int(bool(bad(r, "both")))
        r["buffer"] = {
            **g,
            "ids": (retry or g)["ids"],
            "ms": g["ms"] + (retry or {}).get("ms", 0),
            "peak": max(g["peak"], (retry or {}).get("peak", 0)),
        }
    return {
        **extension(m, a, rows, diag),
        **(
            {"repeat": extension(m, a, rows, diag, "repeat")["share"]}
            if m == "q05"
            else {}
        ),
        "gpu": a["gpu"],
        "version": a["version"],
        "setup": a["setup_ms"],
        "radius": a["radius"],
        "diagnostic": diag,
        "actions": acts,
        "false": false,
        "miss": miss,
        "within": sum(len(bad(r, "bi", "bicold")) for r in rows),
        **{
            k: describe(rows, k)
            for k in ("hot", "cold", "both", "gate", "buffer", "bi")
        },
    }


def analyze():
    keys = [[r["keys"] for r in read(m + "-std")["rows"]] for m in MODELS]
    require(keys[0] == keys[1] == keys[2])
    return {m: analyze_model(m) for m in MODELS}


if __name__ == "__main__":
    (D / "summary.json").write_text(
        json.dumps(analyze(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
