"""Reconcile placement experiments against native references, without CUDA."""

import json
from pathlib import Path

if __package__:
    from .lt_audit import check, describe, failures, metrics, read, require
    from .row_pack import layout
else:
    from lt_audit import check, describe, failures, metrics, read, require
    from row_pack import layout

ROOT = Path(__file__).resolve().parents[1] / "results" / "placement"


def audit(name):
    run = json.loads((ROOT / (name + ".json")).read_text())
    if name == "coarse":
        name = "pilot"
    rows = run["rows"]
    require(run["study"] == name and run["version"] == "0.28.0")
    idx = {"pilot": [2, 5, 9, 10, 19, 20], "all": range(30), "case": [23]}[name]
    old = read("awq32" if name == "case" else "wide")
    require(run["model"] == old["model"] and run["layers"] == old["layers"])
    arms = ["hot", "lanes", "pack"]
    if name != "all":
        arms += ["compact", "shift"]
    repeat = {"hot": 0, "cold": 0}
    heights = {}
    for r, i in zip(rows, idx, strict=True):
        b = old["rows"][i]
        require(all(r[k] == b[k] for k in ("keys", "l", "s", "domain")))
        require(set(r["order"]) == {"cold", *arms} and len(r["order"]) == len(arms) + 1)
        for k in repeat:
            repeat[k] += sum(
                a != v for a, v in zip(r[k]["ids"], b[k]["ids"], strict=True)
            )
        n = len(r["keys"])
        l, s = r["l"], r["s"]
        for k in r["order"]:
            check(r[k], n, 0 if k == "cold" else l - s)
            if k == "cold":
                require(r[k]["patches"] == 0)
                continue
            check(r[k]["prime"], n, 0, 1)
            for phase, start, width in [
                (r[k], l - s, s),
                (r[k]["prime"], 0, l - s + 1),
            ]:
                tag = f"{n * l}/{n * width}"
                plan = run["plans"][tag]
                require(set(plan) == {"qkv", "up", "o", "down"})
                patches = 0
                for p in plan.values():
                    slots = p["slots"]
                    m = p["rows"]
                    require(
                        n * width <= m <= n * l
                        and len(set(slots)) == len(slots) == n * width
                    )
                    require(min(slots) >= 0 and max(slots) < m)
                    require(p["trials"][-1] == [m, "match"])
                    if m == n * l:
                        require(slots == layout(n, l, start, width))
                    if p["direct"]:
                        require(m == n * width and slots == list(range(m)))
                    patches += not p["direct"]
                expected = {"pack": patches, "hot": 0}.get(k, 4)
                require(phase["patches"] == run["layers"] * expected)
                heights[tag] = {
                    t: [v["rows"], v["classes"], v["native_mismatch"]]
                    for t, v in plan.items()
                }
    out = {
        "repeat_changes": repeat,
        "heights": heights,
        "failures": failures(rows, arms),
        "meta": {
            k: run[k]
            for k in [
                "model",
                "gpu",
                "torch",
                "cuda",
                "quantization",
                "offload_gib",
                "setup_ms",
            ]
        },
    }
    for k in arms:
        out[k] = {
            **describe(rows, k),
            "path": metrics([{**r, "both": r[k]} for r in rows]),
            "vs_lanes": describe(rows, k, "lanes")["delta"],
            "length_seconds": {
                str(l): round(sum(r[k]["ms"] for r in rows if r["l"] == l) / 1000, 3)
                for l in sorted({r["l"] for r in rows})
            },
        }
    return out


def reduction():
    data = json.loads((ROOT / "reduce.json").read_text())
    rows = data["rows"]
    require(len(rows) == 12 and len({(r["shape"], r["key"]) for r in rows}) == 12)
    for r in rows:
        m, n = map(int, r["shape"].split("/"))
        for flag in ("True", "False"):
            x = r[flag]
            require([v[0] for v in x["calls"]] == [m, n, r["packed"]])
            require(all(v[3:] == [True, False] for v in x["calls"]))
            require(x["repeat"] == [0, 0])
    return {
        "flag_changes": sum(r["flag_change"][0] > 0 for r in rows),
        **{
            flag: {k: sum(r[flag][k][0] > 0 for r in rows) for k in ["native", "pack"]}
            for flag in ["True", "False"]
        },
    }


if __name__ == "__main__":
    out = {name: audit(name) for name in ["pilot", "coarse", "all", "case"]}
    out["reduce"] = reduction()
    (ROOT / "summary.json").write_text(
        json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
