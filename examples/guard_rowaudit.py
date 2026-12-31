"""Verify raw calls and partition errors into repaired, persistent and introduced."""

import json
from statistics import mean

from .guard_audit import load, require, verify
from .guard_history import D
from .guard_match import audit


def read(name):
    return json.loads((D / (name + ".json")).read_bytes())


def clients(src, meta):
    require(src["input_sha256"] == meta["sha256"])
    keys = [k for x in meta["rows"] for k in x["keys"]]
    old = {k for r in load("qa")["rows"] for k in r["keys"]}
    require(len(set(keys)) == len(keys) == 160 and not old.intersection(keys))
    runs = src["rows"]
    require(len(runs) == 20)
    arms = ["cold", "native", "early", "batch", "rows"]
    refs = {}
    for start in (0, 10):
        order = [r["arm"] for r in runs[start : start + 10]]
        require(sorted(order[:5]) == sorted(arms) and order == order[::-1])
    for n, r in enumerate(runs):
        require(n == r["idx"] and len(r["groups"]) == 20 and len(r["clients"]) == 80)
        for j, x in enumerate(r["groups"], n // 10 * 20):
            require(x["idx"] == j and x["ms"] > 0)
            require(refs.setdefault((r["arm"], j), x["final"]) == x["final"])

    def bad(k):
        return {
            keys[j * 4 + i]
            for j in range(40)
            for i in range(4)
            if refs[k, j][i] != refs["cold", j][i]
        }

    base = bad("native")
    stats = {}
    gaps = {}
    for k in arms:
        visits = []
        for r in runs:
            if r["arm"] != k:
                continue
            latency = sorted(b - a for a, b in r["clients"])
            require(latency[0] > 0)
            durations = []
            rows = triggers = false = 0
            peaks = []
            for x in r["groups"]:
                j = x["idx"]
                h = 256 if j % 4 and k != "cold" else 0
                d = x["draft"]
                v = x["retry"]
                halted = d.get("halted", False)
                verify(d, 4, h, d["steps"] - 1 if halted else 32)
                ref = refs["cold" if k == "cold" else "native", j]
                require(
                    all(
                        ids == z[: len(ids)]
                        for ids, z in zip(d["ids"], ref, strict=True)
                    )
                )
                sel = []
                if h and k in ("rows", "batch"):
                    g = d["row_gaps"]
                    require(len(g) == 4 and all(len(a) == 32 for a in g))
                    require(gaps.setdefault(j, g) == g and d["gap"] == min(map(min, g)))
                    sel = [i for i, a in enumerate(g) if min(a) <= 1 / 64]
                    if sel and k == "batch":
                        sel = list(range(4))
                if h and k == "early":
                    require(halted == (d["gap"] <= 1 / 64))
                    if halted:
                        sel = list(range(4))
                require(x["selected"] == sel and bool(v) == bool(sel))
                peaks.append(d["peak"])
                final = d["ids"].copy()
                if v:
                    verify(v, len(sel), 0)
                    durations.append(v["ms"])
                    peaks.append(v["peak"])
                    triggers += 1
                    rows += len(sel)
                    false += sum(keys[4 * j + i] not in base for i in sel)
                    for i, z in zip(sel, v["ids"], strict=True):
                        final[i] = z
                require(final == x["final"])
            visits.append(
                {
                    "p95": latency[75],
                    "peak": max(peaks),
                    "retry_ms": sum(durations),
                    "service_ms": sum(x["ms"] for x in r["groups"]),
                    "triggers": triggers,
                    "rows": rows,
                    "false_rows": false,
                }
            )
        err = bad(k)
        stats[k] = dict(
            errors=sorted(err),
            new=sorted(err - base),
            persistent=sorted(err & base),
            fixed=sorted(base - err),
            visits=visits,
            **{
                m: round(
                    mean(v[m] for v in visits)
                    * (2 if m in ("triggers", "rows", "false_rows") else 1),
                    3,
                )
                for m in visits[0]
            },
        )
    for r in runs:
        if r["arm"] == "early":
            for x in r["groups"]:
                j = x["idx"]
                if j % 4:
                    t = next(
                        (
                            i
                            for i, a in enumerate(zip(*gaps[j], strict=True), 1)
                            if min(a) <= 1 / 64
                        ),
                        None,
                    )
                    require(
                        x["draft"]["halted"] == (t is not None)
                        and x["draft"]["steps"] == (t or 32)
                    )
    return stats


def width(raw, meta, src):
    require(
        all(
            raw[k] == src[k]
            for k in ("gpu", "model", "input_sha256", "torch", "version")
        )
    )
    refs = {(r["arm"], x["idx"]): x for r in raw["rows"] for x in r["groups"]}
    require(
        [r["idx"] for r in src["rows"]]
        == [j for j in range(40) if refs["rows", j]["selected"]]
    )
    output = []
    for r in src["rows"]:
        j = r["idx"]
        sel = r["selected"]
        full = refs["cold", j]["final"]
        require(sel == refs["rows", j]["selected"])
        require(sorted(r["order"]) == ["compact", "original", "replace", "rotate"])
        for k in r["order"]:
            verify(r[k], len(sel) if k == "compact" else 4, 0)
        require(full == r["original"]["ids"])
        require(r["compact"]["ids"] == refs["rows", j]["retry"]["ids"])
        for idx, i in enumerate(sel):
            v = {
                "key": meta["rows"][j]["keys"][i],
                "batch": j,
                "position": i,
                "compact_position": idx,
                "width": len(sel),
            }
            for k, a in (
                ("compact", idx),
                ("rotate", (i - 1) % 4),
                ("replace", i),
                ("original", i),
            ):
                v[k] = r[k]["ids"][a] != full[i]
            output.append(v)
    return {
        "counts": {
            k: sum(v[k] for v in output)
            for k in ("compact", "rotate", "replace", "original")
        },
        "rows": output,
    }


def packed(src, raw):
    require(
        all(
            raw[k] == src[k]
            for k in ("gpu", "model", "input_sha256", "torch", "version")
        )
    )
    ref = {(r["arm"], x["idx"]): x for r in raw["rows"] for x in r["groups"]}
    jobs = [(j, i) for j in range(40) for i in ref["rows", j]["selected"]]
    totals = []
    require(len(src["rows"]) == 4 * ((len(jobs) + 3) // 4))
    for n in range(4):
        observed = []
        wrong = []
        calls = [x for x in src["rows"] if x["pass"] == n]
        for x in calls:
            verify(x["call"], 4, 0)
            for i, (j, a) in enumerate(x["jobs"]):
                observed.append((j, a))
                if ref["cold", j]["final"][a] != x["call"]["ids"][i]:
                    wrong.append([j, a])
        require(sorted(observed) == jobs and len(calls) == (len(jobs) + 3) // 4)
        totals.append(
            {
                "wrong": wrong,
                "ms": round(sum(x["call"]["ms"] for x in calls), 3),
                "calls": len(calls),
            }
        )
    return totals


def summary():
    service = clients(read("http"), read("rowqa"))
    scores = read("quality")["scores"]
    ids = {k for x in read("rowqa")["rows"] for k in x["keys"]}
    for k, v in service.items():
        require(
            set(scores[k]) == ids
            and all(
                len(x) == 2 and all(0 <= t <= 1 for t in x) for x in scores[k].values()
            )
        )
        v["f1"] = [
            round(mean(z) * 100, 4) for z in zip(*scores[k].values(), strict=True)
        ]
        v["changed_scores"] = [
            sum(scores[k][key][i] != scores["cold"][key][i] for key in ids)
            for i in (0, 1)
        ]
        v["p95_reverse"] = round(mean(x["p95"] for x in v["visits"][1::2]), 3)
    return {
        "packed": packed(read("packed"), read("http")),
        "matched": audit(),
        "service": service,
        "width": width(read("http"), read("rowqa"), read("width")),
    }


if __name__ == "__main__":
    (D / "summary.json").write_bytes((json.dumps(summary(), indent=2) + "\n").encode())
