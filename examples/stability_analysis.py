"""Frozen holdout analysis. No ML dependencies; inferential unit is the cluster."""
import json
import math
import random
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from statistics import mean, median

if __package__:
    from .stability_policy import BYTES_PER_TOKEN, GRID, Policy, fit
else:
    from stability_policy import BYTES_PER_TOKEN, GRID, Policy, fit

ROOT = Path(__file__).resolve().parents[1] / "results"
DATA = ROOT / "stability"
GROUPS = ("squad", "gsm", "stress")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(record):
    rows = record["rows"]
    cal = [r for r in rows if r["split"] == "cal"]
    test = [r for r in rows if r["split"] == "test"]
    require(len(cal) == 108 and len(test) == 324 and cal + test == rows, "split")
    require(len(set((r["group"], r["key"]) for r in rows)) == 432, "duplicate item")
    require(not ({r["cluster"] for r in cal} & {r["cluster"] for r in test}), "leakage")
    policy = fit(cal)
    frozen = record["policy"]
    require(frozen["threshold"] == policy.threshold and frozen["max_bytes"] == policy.max_bytes
            and frozen["utility"].keys() == policy.utility.keys()
            and all(math.isclose(frozen["utility"][g], v, rel_tol=1e-12)
                    for g, v in policy.utility.items()), "policy drift")
    for r in rows:
        require(0 < r["prefix"] < r["tokens"] and r["prefix"] % 64 == 0, "prefix")
        for arm in ("cold", "warm", "probe"):
            a = r[arm]
            require(a["hits"] == (0 if arm == "cold" else r["prefix"]), "cache exposure")
            require(0 < a["ms"] < math.inf and 1 <= len(a["ids"]) <= 8, "invalid HTTP result")
        gaps = r["probe"]["gaps"]
        require(len(gaps) == len(r["probe"]["ids"]) and
                all(math.isfinite(x) and x >= 0 for x in gaps), "margin")
        if r["split"] == "test":
            action = ("bypass" if not policy.admit(r["group"], r["prefix"]) else
                      "retry" if policy.retry(r["probe"]) else "accept")
            require(action == r["action"], "policy not followed")
            out = r["probe"] if action == "accept" else r["recompute"]
            require(action == "accept" or out["hits"] == 0, "recomputation not cold")
            require(r["final_ids"] == out["ids"] and r["final_score"] == out["score"], "output")
            require(r["gate_ms"] >= out["ms"] + (r["probe"]["ms"] if action == "retry" else 0)
                    - 0.001, "unaccounted latency")
    for g in GROUPS:
        require(sum(r["group"] == g for r in test) == 108, "unbalanced holdout")
    return policy, test


def cost(r, arm):
    return r["gate_ms"] if arm == "gate" else r[arm]["ms"]


def bootstrap(rows, arm, seed=20261229, repeats=4000, reference="cold"):
    # Resample articles as units, preserving pairing, all questions and group sizes.
    clusters = defaultdict(lambda: defaultdict(list))
    for r in rows:
        clusters[r["group"]][r["cluster"]].append(r)
    strata = [[(sum(cost(r, reference) for r in block), sum(cost(r, arm) for r in block))
               for block in by_id.values()] for by_id in clusters.values()]
    rng = random.Random(seed)
    samples = []
    for _ in range(repeats):
        cold = variant = 0
        for stratum in strata:
            for x, y in rng.choices(stratum, k=len(stratum)):
                cold += x
                variant += y
        samples.append(100 * (variant / cold - 1))
    samples.sort()
    return [round(samples[i], 3) for i in (int(repeats*.025), math.ceil(repeats*.975)-1)]


def metrics(rows, arm):
    values = sorted(cost(r, arm) for r in rows)
    cluster_errors = set()
    changed = 0
    scores = []
    for r in rows:
        ids = r["final_ids"] if arm == "gate" else r[arm]["ids"]
        score = r["final_score"] if arm == "gate" else r[arm]["score"]
        if score is not None:
            scores.append(score)
        if ids != r["cold"]["ids"]:
            cluster_errors.add(r["cluster"])
            changed += 1
    n = len(set(r["cluster"] for r in rows))
    return dict(n=len(rows), clusters=n, changed=changed, changed_clusters=len(cluster_errors),
                mean_ms=round(mean(values), 3), p50_ms=round(median(values), 3),
                p95_ms=round(values[math.ceil(.95*len(values))-1], 3),
                change_pct=round(100*(sum(values)/sum(cost(r, "cold") for r in rows)-1), 3),
                percentile95=bootstrap(rows, arm) if arm != "cold" else [0, 0],
                correct=sum(scores) if scores and len(scores) == len(rows) else None)


def ablate(rows, policy, first=False):
    # Replay only. Charge the matched cold latency for any counterfactual retry.
    flips = bypass = retry = actual = caught = 0
    time = 0.
    for r in rows:
        p = r["probe"]
        diff = p["ids"] != r["cold"]["ids"]
        actual += diff
        if not policy.admit(r["group"], r["prefix"]):
            time += r["cold"]["ms"]
            bypass += 1
            continue
        time += p["ms"]
        if (p["gaps"][0] if first else min(p["gaps"])) <= policy.threshold:
            time += r["cold"]["ms"]
            retry += 1
            caught += diff
        elif diff:
            flips += 1
    return dict(threshold=policy.threshold, max_bytes=policy.max_bytes, bypass=bypass,
                retry=retry, observed_draft_changes=actual, caught=caught,
                residual_if_cold_stable=flips, estimated_mean_ms=round(time/len(rows), 3))


def compare_invariant(inv, test):
    lookup = {(r["group"], r["key"]): r for r in test}
    matched = []
    for r in inv:
        b = lookup[(r["group"], r["key"])]
        require(r["warm"]["hits"] == b["prefix"] and r["cold"]["hits"] == 0
                and r["tokens"] == b["tokens"], "unmatched control")
        matched.append(b)
    require(len(set(r["cluster"] for r in matched)) == len(inv) == 108, "invariant sample")
    return dict(cold=metrics(inv, "cold"), warm=metrics(inv, "warm"),
                changed_cold_backend=sum(r["cold"]["ids"] != b["cold"]["ids"]
                                         for r, b in zip(inv, matched)),
                matched_default={a: metrics(matched, a) for a in ("cold", "warm", "gate")})


def diagnostics(rows, threshold):
    """Observed draft risk. Replaying the retry decision is not a timed intervention."""
    results = {}
    for label in ("first", "min"):
        risk = []
        for r in rows:
            score = r["probe"]["gaps"][0] if label == "first" else min(r["probe"]["gaps"])
            risk.append((score, r["cold"]["ids"] != r["probe"]["ids"]))
        pos = [s for s, e in risk if e]
        neg = [s for s, e in risk if not e]
        tp = sum(s <= threshold for s in pos)
        fp = sum(s <= threshold for s in neg)
        auc = (mean(1. if i < j else .5 if i == j else 0. for i in pos for j in neg)
               if pos and neg else None)
        results[label] = dict(tp=tp, fp=fp, fn=len(pos)-tp, tn=len(neg)-fp, auc=auc)
    return results


def disagreement_cases(rows):
    cases = []
    for r in rows:
        c, p = r["cold"], r["probe"]
        if c["ids"] == p["ids"]:
            continue
        first = next((i for i, (x, y) in enumerate(zip(c["ids"], p["ids"])) if x != y),
                     min(len(c["ids"]), len(p["ids"])))
        cases.append(dict(group=r["group"], key=r["key"], position=first+1,
                          gap_at_flip=p["gaps"][first] if first < len(p["gaps"]) else None,
                          first_gap=p["gaps"][0], min_gap=min(p["gaps"]),
                          action=r["action"], cold_score=c["score"], warm_score=p["score"],
                          restored=r["final_ids"] == c["ids"]))
    return cases


def random_control(rows):
    """Match the number of retries within each admitted class, sample without replacement."""
    out = {}
    for g in GROUPS:
        pool = [r for r in rows if r["group"] == g and r["action"] != "bypass"]
        n = len(pool)
        if not n:
            continue
        flips = sum(r["probe"]["ids"] != r["cold"]["ids"] for r in pool)
        k = sum(r["action"] == "retry" for r in pool)
        observed = sum(r["probe"]["ids"] != r["cold"]["ids"] and r["action"] == "retry"
                       for r in pool)
        tail = sum(math.comb(flips, j) * math.comb(n-flips, k-j)
                   for j in range(observed, min(flips, k)+1)) / math.comb(n, k)
        out[g] = dict(n=n, flips=flips, retries=k, targeted_caught=observed,
                      expected_uniform_caught=k*flips/n, probability_at_least_observed=tail)
    return out


def analyze(d, inv):
    policy, test = validate(d)
    result = dict(policy=asdict(policy), holdout={}, actions=dict(Counter(r["action"] for r in test)))
    for g in (*GROUPS, "all"):
        rows = [r for r in test if r["group"] == g or g == "all"]
        result["holdout"][g] = {a: metrics(rows, a) for a in ("cold", "warm", "probe", "gate")}
        result.setdefault("gate_vs_warm", {})[g] = dict(
            change_pct=round(100*(sum(cost(r, "gate") for r in rows) /
                                  sum(cost(r, "warm") for r in rows)-1), 3),
            percentile95=bootstrap(rows, "gate", reference="warm"))
    allow = dict.fromkeys(GROUPS, 1.)
    result["threshold_replay"] = [dict(first_only=first, **ablate(test, Policy(t, 20*2**20, allow), first))
                                  for first in (False, True) for t in (0., *GRID)]
    result["budget_replay"] = [ablate(test, Policy(policy.threshold, mb*2**20, policy.utility))
                               for mb in (1, 3, 6, 12, 18, 20)]
    result["random_control"] = random_control(test)
    result["diagnostics"] = diagnostics(test, policy.threshold)
    result["cases"] = disagreement_cases(test)
    result["cal_changes"] = sum(r["cold"]["ids"] != r["probe"]["ids"] for r in d["rows"][:108])
    result["probe_vs_plain"] = sum(r["probe"]["ids"] != r["warm"]["ids"] for r in test)
    require(d["model"] == inv["model"] and d["version"] == inv["version"], "control environment")
    result["invariant"] = compare_invariant(inv["rows"], test)
    result["prime_ms"] = {g: mean(v for r in test if r["group"] == g
                                   for k, v in r.items() if k.endswith("_prime_ms")) for g in GROUPS}
    result["wins_vs_cold"] = sum(r["gate_ms"] < r["cold"]["ms"] for r in test)
    result["logical_mib"] = {
        arm: mean(r["prefix"]*BYTES_PER_TOKEN/2**20 if arm == "warm" or r["action"] != "bypass"
                  else 0 for r in test) for arm in ("warm", "gate")}
    return result


def main():
    load = lambda name: json.loads((DATA / name).read_text(encoding="utf8"))
    summary = analyze(load("adaptive.json"), load("adaptive_inv.json"))
    (DATA / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    print(summary["holdout"]["all"])


if __name__ == "__main__":
    main()
