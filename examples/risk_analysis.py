"""Audit HTTP traces and recover results without importing torch or vLLM."""

import json
import math
from pathlib import Path
from statistics import mean

if __package__:
    from .risk_gate import CAP, decide, expand, optimize, train
else:
    from risk_gate import CAP, decide, expand, optimize, train

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/risk"
MODELS = ("7b", "q05", "smol")


def check(ok):
    if not ok:
        raise ValueError("inconsistent risk trace")


def read(name):
    return json.loads((OUT / (name + ".json")).read_text("utf8"))


def validate(raw, model, mode, levels):
    check(raw["model"] == model and raw["mode"] == mode and raw["trace"] == 724)
    check(raw["levels"] == levels)
    check(raw["blocks"] == (261 if mode in ("fit", "sparse", "fresh") else 304))
    check(raw["kv"] > 0)
    arms = {
        "normal": ["cold", "hot", "fixed", "adaptive"],
        "bi": ["cold", "hot"],
        "fit": ["adaptive"],
        "sparse": ["cold", "hot", "fixed", "adaptive"],
        "fresh": ["cold", "hot", "fixed", "adaptive"],
    }[mode]
    info = {(w["l"], w["arm"]): w for w in raw["tests"]}
    check(len(info) == len(raw["tests"]) == 4 * len(arms))
    for b, l, n, _, cnt in raw["grid"]:
        for arm in arms:
            w = info[l, arm]
            check(
                (w["n"], w["b"]) == (n, b)
                and len(w["keys"]) == len(w["clients"]) == len(w["arrivals"]) == cnt
            )
            check(
                len(w["rows"]) == cnt // b and w["peak"] > raw["kv"] and w["prime"] >= 0
            )
            check(
                all(
                    0 <= a <= s + 1 and s < e
                    for a, (s, e) in zip(w["arrivals"], w["clients"])
                )
            )
            for k, r in enumerate(w["rows"]):
                t = w["clients"][k * b : (k + 1) * b]
                check(
                    max(x[0] for x in t) <= r["start"] + 0.01
                    and r["start"] + r["ms"] <= min(x[1] for x in t) + 0.01
                )
                check(
                    0 <= r["retry_ms"] <= r["ms"]
                    and r["ms"] > 0
                    and len(r["hits"]) == b
                )
                check(
                    all(
                        0 <= x < l and x % 64 == 0 and (arm != "cold" or not x)
                        for x in r["hits"]
                    )
                )
                check(
                    len(r["draft"]) == len(r["final"]) == b
                    and all(len(y) == n for y in r["draft"] + r["final"])
                )
                if arm in ("fixed", "adaptive"):
                    gate = levels if arm == "adaptive" else [CAP, CAP]
                    check(len(r["gaps"]) == b and all(len(g) == n for g in r["gaps"]))
                    for g in r["gaps"]:
                        for i, x in enumerate(g):
                            disabled = (
                                mode in ("sparse", "fresh")
                                and arm == "adaptive"
                                and gate[i * len(gate) // n] < 0
                            )
                            check(x == -1 if disabled else 0 <= x < math.inf)
                    check(r["selected"] == decide(r["gaps"], gate))
                else:
                    check(not r["selected"] and r["gaps"] is None)
                check(
                    all(
                        x == r["final"][i]
                        for i, x in enumerate(r["draft"])
                        if i not in r["selected"]
                    )
                )
    return info


def peak_clients(pairs):
    events = sorted((v, 1 - 2 * k) for pair in pairs for k, v in enumerate(pair))
    active = peak = 0
    for _, x in events:
        active += x
        peak = max(peak, active)
    return peak


def metrics(windows, refs, own=None):
    tp = fp = fn = diff = cross = calls = err = hits = tokens = zeros = 0
    times = []
    span = prime = service = retry = 0.0
    for w in windows:
        l = w["l"]
        ref = refs[l, "cold"]
        check(ref["keys"] == w["keys"] and ref["arrivals"] == w["arrivals"])
        times.extend(e - s for s, e in w["clients"])
        span += max(e for s, e in w["clients"])
        prime += w["prime"]
        for k, r in enumerate(w["rows"]):
            calls += int(bool(r["selected"]))
            retry += r["retry_ms"]
            service += r["ms"]
            hits += sum(r["hits"])
            zeros += r["hits"].count(0)
            tokens += l * w["b"]
            for i, d in enumerate(r["draft"]):
                y = r["final"][i]
                c = ref["rows"][k]["final"][i]
                target = own[l, "cold"]["rows"][k]["final"][i] if own else c
                flagged = i in r["selected"]
                tp += int(flagged and d != target)
                fp += int(flagged and d == target)
                fn += int(not flagged and d != target)
                diff += int(y != target)
                cross += int(y != c)
                err += int(flagged and y != target)
    f = lambda x: round(x, 3)
    return {
        "n": len(times),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "diff": diff,
        "vs_default": cross,
        "retry_diff": err,
        "calls": calls,
        "span": f(span),
        "prime": f(prime),
        "inclusive": f(span + prime),
        "service": f(service),
        "retry": f(retry),
        "mean": f(mean(times)),
        "p95": f(sorted(times)[math.ceil(0.95 * len(times)) - 1]),
        "peak": f(max(w["peak"] for w in windows) / 2**20),
        "hit_pct": f(100 * hits / tokens),
        "zero_hits": zeros,
        "concurrent": max(peak_clients(w["clients"]) for w in windows),
        "late": f(
            max(
                s - a for w in windows for a, (s, e) in zip(w["arrivals"], w["clients"])
            )
        ),
    }


def offline(rows, levels):
    tp = fp = fn = calls = 0
    for r in rows:
        chosen = decide(r["gaps"], levels)
        calls += int(bool(chosen))
        for i, (x, y) in enumerate(zip(r["draft"], r["cold"])):
            tp += int(i in chosen and x != y)
            fp += int(i in chosen and x == y)
            fn += int(i not in chosen and x != y)
    return {"tp": tp, "fp": fp, "fn": fn, "calls": calls}


def model_results(key):
    norm = read(key + "-normal")
    cal = norm["cal"]
    check(len(cal) == 16)
    prior = json.loads((ROOT / "results/shape/natural.json").read_text("utf8"))
    previous = {i for w in prior["windows"] for i in w["keys"]}
    seen = {i for w in cal for i in w["keys"]}
    check(not seen & previous)
    check(len(seen) == 56)
    for r in cal:
        check(len(r["draft"]) == len(r["cold"]) == len(r["gaps"]) == len(r["keys"]))
        check(
            all(
                len(x) == len(y) == len(g) and all(0 <= z < math.inf for z in g)
                for x, y, g in zip(r["draft"], r["cold"], r["gaps"])
            )
        )
    thresholds = {
        "normal": train(cal),
        "fit": train(cal),
        "bi": None,
        "sparse": optimize(cal),
        "fresh": optimize(expand(norm)),
    }
    data = {}
    pools = {}
    results = {}
    for mode, levels in thresholds.items():
        raw = read(key + "-" + mode)
        for attr in ("version", "torch", "gpu", "grid"):
            check(raw[attr] == norm[attr])
        pools[mode] = raw["kv"] / 2**20
        data[mode] = validate(raw, norm["model"], mode, levels)
    check(
        pools["normal"] == pools["bi"]
        and pools["fit"] == pools["sparse"] == pools["fresh"]
        and pools["normal"] * 261 == pools["fit"] * 304
    )
    gates = {
        "fixed": [CAP, CAP],
        "tie": [0.0, 0.0],
        "phase": thresholds["normal"],
        "global": optimize(cal, 1),
        "two": optimize(cal, 2),
        "four": thresholds["sparse"],
    }
    for cohort, modes in [
        ("A", ("normal", "fit", "bi")),
        ("B", ("sparse",)),
        ("C", ("fresh",)),
    ]:
        ref = data[modes[0]]
        keys = {i for (l, a), w in ref.items() if a == "cold" for i in w["keys"]}
        if cohort == "C":
            gates["expanded"] = thresholds["fresh"]
            check(len(keys) == 72)
        else:
            anchor = ref[2048, "cold"]
            check(len(keys) == 32)
            for w in ref.values():
                check(
                    w["keys"] == anchor["keys"][: len(w["keys"])]
                    and w["arrivals"] == anchor["arrivals"][: len(w["keys"])]
                )
        check(not keys & seen)
        check(not keys & previous)
        seen.update(keys)
        trial = {}
        for m in modes:
            for arm in sorted({a for l, a in data[m]}):
                windows = [w for (l, a), w in data[m].items() if a == arm]

                def summarize(ws, mode=m, control=ref):
                    return metrics(ws, control, data[mode] if mode == "bi" else None)

                trial[m + "-" + arm] = {
                    "all": summarize(windows),
                    **{str(w["l"]): summarize([w]) for w in windows},
                }
        observations = [
            {
                "draft": r["draft"],
                "cold": ref[l, "cold"]["rows"][j]["final"],
                "gaps": r["gaps"],
            }
            for (l, a), w in ref.items()
            if a == "fixed"
            for j, r in enumerate(w["rows"])
        ]
        results[cohort] = {
            "unique": len(keys),
            "trial": trial,
            "offline": {k: offline(observations, t) for k, t in gates.items()},
        }
    return dict(
        name=norm["model"],
        gpu=norm["gpu"],
        version=norm["version"],
        pools=pools,
        levels=gates,
        cal={k: offline(cal, t) for k, t in gates.items() if k != "expanded"},
        **results,
    )


def revisit():
    prior = json.loads((ROOT / "results/shape/natural.json").read_text("utf8"))
    run = read("revisit")
    levels = train(read("7b-normal")["cal"])
    check(run["levels"] == levels and len(run["windows"]) == 4)
    results = {}
    for arm, gate in {
        "warm": None,
        "fixed": [CAP, CAP],
        "adaptive": levels,
        "tie": [0.0, 0.0],
    }.items():
        tp = fp = fn = diff = changed = calls = 0
        ms = retry = 0.0
        for w, old in zip(run["windows"], prior["windows"]):
            check(
                w["keys"] == old["keys"]
                and w["prefix"] == old["prefix"]
                and len(w["source"]) == len(old["source"])
            )
            path = "warm" if gate is None else "draft"
            tickets = []
            if gate is not None:
                retry += w[arm]["ms"]
                calls += len(w[arm]["runs"])
            for i, (r, o) in enumerate(zip(w["source"], old["source"])):
                ms += r[path]["ms"]
                selected = decide(r["gaps"], gate) if gate is not None else []
                tickets.extend([i, j] for j in selected)
                for j, (d, c) in enumerate(zip(r[path]["ids"], o["cold"]["ids"])):
                    y = w[arm]["ids"][i][j] if gate is not None else d
                    check(j in selected or y == d)
                    changed += int(d != o[path]["ids"][j])
                    tp += int(j in selected and d != c)
                    fp += int(j in selected and d == c)
                    fn += int(j not in selected and d != c)
                    diff += int(y != c)
            if gate is not None:
                check(w[arm]["tickets"] == tickets)
        results[arm] = {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "diff": diff,
            "changed": changed,
            "ms": round(ms + retry, 3),
            "retry": round(retry, 3),
            "calls": calls,
        }
    return results


def analyze():
    return {"models": {key: model_results(key) for key in MODELS}, "revisit": revisit()}


if __name__ == "__main__":
    (OUT / "summary.json").write_text(
        json.dumps(analyze(), indent=2) + "\n", encoding="utf8"
    )
