"""Audit the disjoint AWQ target set, HTTP service, and measured grid bound."""

import json
import math
from pathlib import Path
from statistics import mean, median

if __package__:
    from .lt_audit import check, describe, failures, metrics, read, require
    from .slot_capacity import solve
else:
    from lt_audit import check, describe, failures, metrics, read, require
    from slot_capacity import solve

D = Path(__file__).resolve().parents[1] / "results" / "slots"
ARMS = ("hot", "lanes", "pack")


def load(name):
    return json.loads((D / (name + ".json")).read_text(encoding="utf8"))


def validate(x, b, h, steps=32):
    check(x, b, h, steps)
    require(x["actual_hits"] == [h] * b)
    if h:
        require(x["patches"] % 48 == 0)


def clients(data, ref, route=False):
    results = {}
    require(
        [r["arm"] for r in data]
        == (
            ["cold", "pack", "route", "route", "pack", "cold"]
            if route
            else ["hot", "lanes", "pack", "pack", "lanes", "hot"]
        )
    )
    wanted = [i for i, x in enumerate(ref) if len(x["keys"]) == 4]
    require(len(wanted) == 21)
    for run in data:
        k = run["arm"]
        errors = 0
        require([g["idx"] for g in run["groups"]] == wanted)
        for g in run["groups"]:
            r = ref[g["idx"]]
            arm = ("cold" if r["l"] == 512 else "pack") if k == "route" else k
            require(g["arm"] == arm)
            validate(g["gen"], 4, 0 if arm == "cold" else r["l"] - r["s"])
            if arm == "cold":
                require(g["prime"] is None)
            else:
                validate(g["prime"], 4, 0, 1)
            require(g["gen"]["ids"] == g["final"] == r[arm]["ids"])
            errors += sum(
                a != b for a, b in zip(g["final"], r["cold"]["ids"], strict=True)
            )
        c = run["clients"]
        lat = sorted(b - a for a, b in c)
        require(len(c) == 84 and min(lat) > 0)
        results.setdefault(k, []).append(
            {
                "errors": errors,
                "makespan": max(b for a, b in c),
                "p50": median(lat),
                "p95": lat[math.ceil(0.95 * len(c)) - 1],
                "concurrency": max(sum(a <= start < b for a, b in c) for start, _ in c),
                "peak": max(
                    g[t]["peak"]
                    for g in run["groups"]
                    for t in ("prime", "gen")
                    if g[t] is not None
                ),
            }
        )
    return {
        k: {
            "runs": runs,
            **{
                t: round(mean(r[t] for r in runs), 3)
                for t in ("p50", "p95", "makespan", "peak")
            },
        }
        for k, runs in results.items()
    }


def fresh(src):
    rows = src["rows"]
    manifest = load("inputs")
    require(len(rows) == 35 and src["input_sha256"] == manifest["sha256"])
    require(src["layers"] == 48 and src["model"] == read("awq14")["model"])
    ids = [i for r in rows for i in r["keys"]]
    require(len(set(ids)) == len(ids) == 104)
    require(
        not set(ids).intersection(
            "math-" + str(i) for r in read("7b-rank")["rows"] for i in r["keys"]
        )
    )
    for row, record in zip(rows, manifest["rows"], strict=True):
        require(all(row[k] == v for k, v in record.items()))
        require(set(row["order"]) == {"cold", *ARMS} and len(row["order"]) == 4)
        n = len(row["keys"])
        for k in row["order"]:
            validate(row[k], n, 0 if k == "cold" else row["l"] - row["s"])
            if k != "cold":
                validate(row[k]["prime"], n, 0, 1)
            require(row[k]["patches"] == (0 if k in ("cold", "hot") else 192))
    caps = {}
    for key, plan in src["plans"]["2048/1024"].items():
        c = plan["capacity"]
        require(
            sum(c["demand"]) == 1024
            and [r[0] for r in c["supply"]] == list(range(16, 2049, 16))
        )
        require(all(sum(row[1:]) <= row[0] for row in c["supply"]))
        caps[key] = solve(c)
    out = {
        "capacity": caps,
        "failures": failures(rows, ARMS),
        "cold_ms": round(sum(r["cold"]["ms"] for r in rows), 3),
    }
    for k in ARMS:
        out[k] = {
            **describe(rows, k),
            "path": metrics([{**r, "both": r[k]} for r in rows]),
            "vs_lanes": describe(rows, k, "lanes")["delta"],
            "seconds": {
                str(l): round(sum(r[k]["ms"] for r in rows if r["l"] == l) / 1000, 3)
                for l in sorted({r["l"] for r in rows})
            },
        }
    return out


def sweep():
    rows = load("sweep")["rows"]
    require(
        set(rows) == {f"{n}/{k}" for n in (0, 47) for k in ("qkv", "up", "o", "down")}
    )
    for v in rows.values():
        require(
            sum(v["demand"]) == 1024
            and [r[0] for r in v["supply"]] == list(range(1, 2049))
        )
    return {k: solve(v) for k, v in rows.items()}


def audit():
    a = load("fresh")
    b = load("clients")
    require(
        all(
            a[t] == b[t]
            for t in ["model", "gpu", "input_sha256", "version", "torch", "cuda"]
        )
    )
    for tag, plan in a["plans"].items():
        for k, v in plan.items():
            require(v["slots"] == b["plans"][tag][k]["slots"])
    return {
        "fresh": fresh(a),
        "sweep": sweep(),
        "clients": clients(b["rows"][:6], a["rows"]),
        "route": clients(b["rows"][6:], a["rows"], True),
        "search_ms": [a["setup_ms"], b["setup_ms"]],
    }


if __name__ == "__main__":
    (D / "summary.json").write_text(
        json.dumps(audit(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
