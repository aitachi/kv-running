"""Reconcile actual prefix hits and first-call reuse against cold IDs."""

import json
import math
import random
from pathlib import Path
from statistics import mean, median

if __package__:
    from .lt_audit import failures, metrics, read, require
    from .slot_audit import validate
    from .turn_run import ARMS, policy
else:
    from lt_audit import failures, metrics, read, require
    from slot_audit import validate
    from turn_run import ARMS, policy

D = Path(__file__).resolve().parents[1] / "results" / "turns"
CORE = ("cold", "first_hot", "first_pack")


def load(name):
    return json.loads((D / (name + ".json")).read_text(encoding="utf8"))


def effect(x, y):
    return round(100 * (x / y - 1), 2)


def validate_row(gen, r, k):
    b = len(r["keys"])
    arm = policy(k, r["turn"], r["l"])
    validate(gen, b, 0 if arm == "cold" else r["l"] - r["s"])
    require(gen["patches"] == (192 if arm == "pack" else 0))


def overview(rows, k):
    def bad(r):
        return [
            v
            for v, x, y in zip(r["keys"], r[k]["ids"], r["cold"]["ids"], strict=True)
            if x != y
        ]

    groups = [rows[i : i + 4] for i in range(0, 56, 4)]

    def totals(rs):
        return {
            "ms": round(sum(r[k]["ms"] for r in rs), 3),
            "n": sum(len(bad(r)) for r in rs),
            "peak": round(max(r[k]["peak"] for r in rs), 3),
        }

    def ratio(gs):
        return effect(
            sum(r[k]["ms"] for g in gs for r in g),
            sum(r["cold"]["ms"] for g in gs for r in g),
        )

    rng = random.Random(442)
    vals = sorted(ratio(rng.choices(groups, k=len(groups))) for _ in range(4000))
    out = {
        **totals(rows),
        "errors": [v for r in rows for v in bad(r)],
        "delta": [ratio(groups), vals[99], vals[3899]],
        "length": {
            str(l): totals([r for r in rows if r["l"] == l])
            for l in [512, 2048, 4096, 8192]
        },
        "cumulative": [totals([r for r in rows if r["turn"] < j]) for j in range(1, 5)],
    }
    if k != "cold":
        out["reuse_path"] = metrics([{**r, "both": r[k]} for r in rows if r["turn"]])
        out["first_path"] = metrics(
            [{**r, "both": r[k]} for r in rows if not r["turn"]]
        )
    return out


def engine(src):
    meta = load("inputs")
    require(src["input_sha256"] == meta["sha256"] and src["study"] == "turns")
    rows = src["rows"]
    require(len(rows) == 56)
    seen = set()
    for j, (r, t) in enumerate(zip(rows, meta["rows"], strict=True)):
        require(r["idx"] == j and t["group"] == j // 4 and t["turn"] == j % 4)
        require(sorted(r["order"]) == sorted(CORE))
        require(not seen.intersection(t["keys"]))
        seen.update(t["keys"])
        r.update(t)
        for k in CORE:
            validate_row(r[k], r, k)
    require(len(seen) == 184)
    for old in ("slots/inputs", "kernel/awq14"):
        for r in json.loads((D.parent / (old + ".json")).read_text())["rows"]:
            require(not seen.intersection(r["keys"]))
    require(
        not seen.intersection(
            "math-" + str(i) for r in read("7b-rank")["rows"] for i in r["keys"]
        )
    )
    return {
        **{k: overview(rows, k) for k in CORE},
        "failures": failures(rows, CORE[1:]),
    }


def service(src, ref):
    require(src["study"] == "service" and src["input_sha256"] == ref["input_sha256"])
    require(len(src["rows"]) == 24)
    res = {k: [] for k in ARMS}
    for block in range(2):
        expected = list(ARMS)
        random.Random(146 + block).shuffle(expected)
        for run, k in zip(
            src["rows"][block * 12 : (block + 1) * 12],
            expected + expected[::-1],
            strict=True,
        ):
            require(run["block"] == block and k == run["arm"])
            errors = []
            mismatch = 0
            mem = []
            prime_ms = 0
            for j, g in zip(
                range(20 * block, 20 * block + 20), run["groups"], strict=True
            ):
                r = ref["rows"][j]
                require(g["idx"] == j and g["arm"] == policy(k, r["turn"], r["l"]))
                require(g["final"] == g["gen"]["ids"])
                validate_row(g["gen"], r, k)
                mem.append(g["gen"]["peak"])
                if k in ("hot", "pack") and not r["turn"]:
                    validate(g["prime"], 4, 0, 1)
                    prime_ms += g["prime"]["ms"]
                    mem.append(g["prime"]["peak"])
                else:
                    require(g["prime"] is None)
                errors.extend(
                    v
                    for v, x, y in zip(
                        r["keys"], g["final"], r["cold"]["ids"], strict=True
                    )
                    if x != y
                )
                if k in CORE:
                    mismatch += sum(
                        x != y for x, y in zip(g["final"], r[k]["ids"], strict=True)
                    )
            c = run["clients"]
            lat = sorted(b - a for a, b in c)
            require(len(c) == 80 and min(lat) > 0)
            res[k].append(
                {
                    "block": block,
                    "errors": errors,
                    "monitor_mismatch": mismatch if k in CORE else None,
                    "ms": max(b for a, b in c),
                    "p50": median(lat),
                    "p95": lat[math.ceil(0.95 * len(lat)) - 1],
                    "peak": max(mem),
                    "prime_ms": prime_ms,
                    "overlap": max(sum(a <= start < b for a, b in c) for start, _ in c),
                }
            )
    out = {}
    for k, runs in res.items():
        by_block = [
            set().union(*(set(t["errors"]) for t in runs if t["block"] == j))
            for j in range(2)
        ]
        out[k] = {
            "runs": runs,
            "errors": sorted(set().union(*by_block)),
            **{
                m: round(mean(t[m] for t in runs), 3)
                for m in ["ms", "p50", "p95", "prime_ms", "peak"]
            },
        }
        for key in ("cold", "first_hot", "pack"):
            out[k]["vs_" + key] = {
                m: effect(out[k][m], mean(t[m] for t in res[key]))
                for m in ["ms", "p95"]
            }
    later = {v for r in ref["rows"][:40] if r["turn"] for v in r["keys"]}
    require(len(later) == 120)
    once = set(out["hot"]["errors"])
    seeded = set(out["first_hot"]["errors"])
    out["write_effect"] = {
        "first_only": sorted(once - later),
        "later_fixed": sorted((once & later) - seeded),
        "later_added": sorted(seeded - once),
        "later_shared": sorted(seeded & once),
    }
    return out


def audit():
    a = load("turns")
    b = load("service")
    require(
        all(a[t] == b[t] for t in ["model", "version", "gpu", "cuda", "torch", "plans"])
    )
    return {
        "engine": engine(a),
        "service": service(b, a),
        "search_ms": [a["setup_ms"], b["setup_ms"]],
    }


if __name__ == "__main__":
    (D / "summary.json").write_text(
        json.dumps(audit(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
