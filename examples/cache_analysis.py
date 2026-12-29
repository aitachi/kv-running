"""Validate archived HTTP traces and aggregate matched AB/BA rounds. Standard library only."""
import json
import os
import math
import statistics
from pathlib import Path

ROOT = Path(os.getenv("KV_PROBE_DIR", Path(__file__).resolve().parents[1] / "results" / "ablation"))
JOBS = [(d, q) for q in range(3) for d in range(12)]
TARGET = (6, 2)
METRICS = ("time_to_first_token", "request_prefill_time", "request_decode_time")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_row(row, mode):
    hits = row["cached"]
    if mode in ("off", "chunked", "invariant_off"):
        require(hits in (0, None), "unexpected cache hit while disabled")
    else:
        require(type(hits) is int and 0 <= hits < row["tokens"] and hits % 64 == 0,
                "invalid page count")
    require(len(row["ids"]) == 4 and all(type(t) is int for t in row["ids"]), "bad token IDs")
    require(math.isfinite(row["ms"]) and row["ms"] > 0, "invalid elapsed time")


def first_difference(reference, ids):
    for i, (a, b) in enumerate(zip(reference, ids)):
        if a != b:
            return i
    return min(len(reference), len(ids)) if len(reference) != len(ids) else None


def summarize(data, baseline):
    mode = data["mode"]
    require(data["target"] == baseline["target"] and data["model"] == baseline["model"]
            and data["version"] == baseline["version"], "incompatible controls")
    require([(p["rep"], p["requested"]) for p in data["probes"]] ==
            [(r, n) for r in range(3) for n in range(0, 257, 64)], "incomplete probes")
    probes = {}
    for row in data["probes"]:
        check_row(row, mode)
        n = row["requested"]
        require(row["tokens"] == len(data["target"]) == 306, "prompt length changed")
        require(len(row["top"]) == 4 and all(len(step) == 5 for step in row["top"]),
                "missing top candidates")
        if mode not in ("off", "chunked", "invariant_off"):
            require(row["cached"] == n, "priming missed")
        top = row["top"][0]
        require(top[f'token_id:{row["ids"][0]}'] == max(top.values()), "not greedy")
        # Difference in log probabilities equals difference in logits for a common softmax.
        margin = top["token_id:18614"] - top["token_id:3555"]
        probes.setdefault(str(n), []).append([row["ids"][0], round(margin, 8)])
    require(len(data["trials"]) == 12 and len(baseline["trials"]) == 12, "incomplete run")
    require("".join(t["policy"] for t in data["trials"]) == "ABBA" * 3, "incomplete ABBA")
    control = {tuple(r["job"]): r for r in baseline["trials"][0]["rows"]}
    local = {tuple(r["job"]): r for r in data["trials"][0]["rows"]}
    require(set(control) == set(JOBS) and set(local) == set(JOBS), "invalid baseline jobs")
    prev = data["initial"]
    rounds = []
    for trial in data["trials"]:
        rows = trial["rows"]
        jobs = JOBS if trial["policy"] == "A" else sorted(JOBS)
        require([tuple(r["job"]) for r in rows] == jobs, "job order changed")
        local_diff, control_diff = [], []
        for job, row in zip(jobs, rows):
            check_row(row, mode)
            require(row["tokens"] == control[job]["tokens"], "token count changed")
            if job == TARGET:
                require(row["tokens"] == len(data["target"]), "target length changed")
            if job[1] == 0:
                require(not row["cached"], "unexpected warm start")
            for ref, diff in ((local, local_diff), (control, control_diff)):
                pos = first_difference(ref[job]["ids"], row["ids"])
                if pos is not None:
                    diff.append([*job, pos])
                elif ref[job]["text"] != row["text"]:
                    raise ValueError("text changed for identical IDs")
        values = {}
        for name in METRICS:
            key = name + "_seconds_"
            curr = trial["metrics"]
            count = curr[key + "count"] - prev[key + "count"]
            require(count == len(rows), f"{mode}: {name} count {count}")
            delta = curr[key + "sum"] - prev[key + "sum"]
            require(math.isfinite(delta) and delta >= 0, "invalid histogram sum")
            values[name + "_ms"] = delta * 1000 / count
        prev = trial["metrics"]
        rounds.append(dict(policy=trial["policy"], total_ms=sum(r["ms"] for r in rows),
                           hits=sum(r["cached"] or 0 for r in rows),
                           tokens=sum(r["tokens"] for r in rows),
                           local_diff=local_diff, control_diff=control_diff, **values))
    stats = {}
    for policy in "AB":
        subset = [r for r in rounds if r["policy"] == policy]
        samples = sorted(r["ms"] for t in data["trials"] if t["policy"] == policy for r in t["rows"])
        stats[policy] = dict(
            hit_pct=100 * sum(r["hits"] for r in subset) / sum(r["tokens"] for r in subset),
            p95_ms=samples[math.ceil(.95 * len(samples)) - 1],
            local_changes=sum(len(r["local_diff"]) for r in subset),
            control_changes=sum(len(r["control_diff"]) for r in subset),
            **{k: statistics.mean(r[k] for r in subset) for k in ("total_ms", *values)})
    # Pair adjacent rounds, retaining direction even in BA pairs.
    deltas = []
    for i in range(0, len(rounds), 2):
        a, b = sorted(rounds[i:i+2], key=lambda r: r["policy"])
        deltas.append(100 * (b["total_ms"] / a["total_ms"] - 1))
    return dict(probes=probes, stats=stats, pair_delta_pct=deltas,
                median_pair_delta_pct=statistics.median(deltas), rounds=rounds)


def sweep_summary(rows):
    require(len(rows) == 72, "incomplete length sweep")
    totals = {}
    for n in (64, 256, 512, 1024, 1536, 1920):
        cases = [r for r in rows if r["prefix"] == n]
        require(len(cases) == 12, "unexpected number of pairs")
        cold, warm, differences = [], [], []
        for rep in range(6):
            pair = [x for x in cases if x["rep"] == rep]
            require([x["warm"] for x in pair] == ([True, False] if rep % 2 else [False, True]),
                    "missing or unbalanced pair")
            c, w = sorted(pair, key=lambda x: x["warm"])
            for row in (c, w):
                check_row(row, "large")
            require(c["tokens"] == w["tokens"] == n + 50 and c["cached"] == 0
                    and w["cached"] == n, "invalid length comparison")
            cold.append(c["ms"])
            warm.append(w["ms"])
            if c["ids"] != w["ids"]:
                differences.append(rep)
        ratios = [100 * (w / c - 1) for c, w in zip(cold, warm)]
        totals[str(n)] = dict(cold_median=statistics.median(cold), warm_median=statistics.median(warm),
                              wins=sum(v < 0 for v in ratios), differences=differences,
                              paired_median_pct=statistics.median(ratios), deltas_pct=ratios)
    return totals


def rounded(obj):
    if isinstance(obj, float):
        return round(obj, 6)
    if isinstance(obj, dict):
        return {k: rounded(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rounded(v) for v in obj]
    return obj


def main():
    baseline = json.loads((ROOT / "off.json").read_text(encoding="utf8"))
    results = {}
    for mode in ("off", "small", "large", "chunked", "invariant", "invariant_off"):
        data = json.loads((ROOT / f"{mode}.json").read_text(encoding="utf8"))
        require(data["mode"] == mode, "wrong mode")
        results[mode] = summarize(data, baseline)
        print(mode, results[mode]["stats"])
    # Same-kernel control separates run-to-run numerical changes from APC effects.
    invariant = json.loads((ROOT / "invariant.json").read_text(encoding="utf8"))
    invariant_off = json.loads((ROOT / "invariant_off.json").read_text(encoding="utf8"))
    compare = summarize(invariant, invariant_off)
    results["invariant_check"] = {
        "requests": sum(len(t["rows"]) for t in invariant["trials"]),
        "different_from_matched_off": sum(s["control_changes"] for s in compare["stats"].values()),
        "probe_disagreements": sum(
            r["top"] != invariant_off["probes"][0]["top"]
            for run in (invariant, invariant_off) for r in run["probes"]
        ),
    }
    results["lengths"] = sweep_summary(json.loads((ROOT / "lengths.json").read_text(encoding="utf8")))
    (ROOT / "summary.json").write_text(json.dumps(rounded(results), indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
