"""Paired analysis. Pure Python, no model, no GPU and no network required."""
from collections import defaultdict, Counter
from statistics import mean
import json
import random
import math
from pathlib import Path

DATA = Path(__file__).resolve().parents[1]/"results"/"engine"
MODELS = ("Qwen2.5-0.5B-Instruct", "SmolLM2-135M-Instruct")


def check(truth, why):
    if not truth:
        raise ValueError(why)


def load(model, suffix=""):
    r = json.loads((DATA/(model+suffix+".json")).read_text())
    check(r["model"] == model, "wrong model")
    return r


def fit(rows, floor=0.):
    """Max failed-draft margin. Floor can only enlarge the rejection set."""
    check(rows and math.isfinite(floor) and floor >= 0, "invalid calibration")
    tau = floor
    for r in rows:
        check(r["split"] == "cal", "leakage")
        gaps = r["late"]["gaps"]
        check(gaps and all(0 <= x < math.inf for x in gaps), "invalid score")
        if r["cold"]["ids"] != r["late"]["ids"]:
            tau = max(tau, min(gaps))
    return tau


def interval(samples, repeats=4000):
    """(stratum, cluster, reference ms, treatment ms); ratio of totals."""
    strata = defaultdict(lambda: defaultdict(lambda: [0., 0.]))
    for group, key, a, b in samples:
        check(0 < a < math.inf and 0 < b < math.inf, "time")
        pair = strata[group][key]
        pair[0] += a
        pair[1] += b
    groups = [list(s.values()) for s in strata.values()]
    rng = random.Random(721)
    sims = []
    for _ in range(repeats):
        a = b = 0.
        for g in groups:
            for x, y in rng.choices(g, k=len(g)):
                a += x
                b += y
        sims.append(100*(b/a-1))
    sims.sort()
    return [round(sims[i], 3) for i in (int(.025*repeats), math.ceil(.975*repeats)-1)]


def metrics(rows, arm, base="warm", ci=True):
    times = [r[arm]["ms"] for r in rows]
    m = mean(times)
    ids = lambda r, a=arm: r[a].get("retry_ids", r[a]["ids"])
    changes = sum(ids(r) != r["cold"]["ids"] for r in rows)
    retried = sum(bool(r[arm].get("retry")) for r in rows)
    v = dict(n=len(rows), mean=round(m, 4), p95=sorted(times)[math.ceil(len(rows)*.95)-1],
             diff=changes, retries=retried,
             pct=round(100*(m/mean(r[base]["ms"] for r in rows)-1), 3))
    v["post_retry_diff"] = sum(bool(r[arm].get("retry")) and ids(r) != r["cold"]["ids"] for r in rows)
    v["corrected"] = sum(ids(r)==r["cold"]["ids"] and ids(r,base)!=r["cold"]["ids"] for r in rows)
    v["introduced"] = sum(ids(r)!=r["cold"]["ids"] and ids(r,base)==r["cold"]["ids"] for r in rows)
    if ci and base != arm:
        v["ci"] = interval([(r["group"], r["cluster"], r[base]["ms"], r[arm]["ms"]) for r in rows])
    return v


def serial(raw):
    check(raw["blocks"]==64 and raw["version"]=="0.30.0", "engine")
    rows = raw["rows"]
    check(len(rows) == 432 and len({(r["group"], r["key"]) for r in rows}) == 432, "count")
    cal, test = rows[:108], rows[108:]
    check(not ({r["cluster"] for r in cal} & {r["cluster"] for r in test}), "cluster leak")
    tau = fit(cal)
    check(tau == raw["tau"], "policy drift")
    arms = ("cold", "warm", "late", "early")
    for i, r in enumerate(rows):
        threshold = 0. if i < 108 else tau
        check(r["split"] == ("cal" if i < 108 else "test"), "split")
        check(sorted(r["order"]) == sorted(("cold","late") if i < 108 else arms), "order")
        for a in r["order"]:
            obs = r[a]
            check(obs["hits"] == (0 if a=="cold" else r["prefix"]), "exposure")
            check(0 < obs["ms"] < math.inf and 1 <= len(obs["ids"]) <= 8, "result")
            if a in ("early","late"):
                gaps = obs["gaps"]
                check(len(gaps)==len(obs["ids"]) and all(0<=x<math.inf for x in gaps), "gaps")
                check((min(gaps)<=threshold) == obs["risk"] == ("retry" in obs), "decision")
                if a=="early":
                    check(all(x>threshold for x in gaps[:-1]) and
                          (obs["ids"][-1]==40017) == obs["risk"], "late stop")
    test = json.loads(json.dumps(test))
    cases = []
    for r in test:
        for a in ("late","early"):
            if r[a]["risk"]:
                r[a]["retry_ids"] = r[a]["retry"]
        if r["warm"]["ids"] != r["cold"]["ids"]:
            cases.append(dict(group=r["group"], key=r["key"], gap=min(r["late"]["gaps"]),
                              retry=r["early"]["risk"], restored=r["early"].get(
                                  "retry", r["early"]["ids"]) == r["cold"]["ids"]))
    result = dict(tau=tau, cases=cases, cal_errors=sum(
        r["late"]["ids"] != r["cold"]["ids"] for r in cal),
        arms={a: metrics(test, a) for a in arms},
        early_vs_late=metrics(test, "early", "late"),
        draft_mismatch=sum(r["late"]["ids"] != r["warm"]["ids"] for r in test),
        saved_steps=sum(len(r["late"]["ids"])-len(r["early"]["ids"]) for r in test),
        failed_retries=sum(r["early"]["risk"] and r["early"]["retry"]!=r["cold"]["ids"] for r in test))
    # Consecutive blocks of 12 in actual collection order preserve local drift.
    result["time_blocks"] = {a:interval([(0,i//12,r["warm"]["ms"],r[a]["ms"])
                                         for i,r in enumerate(test)]) for a in ("late","early")}
    result["thirds"] = [{a:round(mean(r[a]["ms"] for r in test[i:i+108]),3)
                         for a in arms} for i in (0,108,216)]
    result["replay"] = []
    for t in sorted({0., 1/128, 1/64, 1/32, 1/16, 1/8, tau}):
        flagged = [r for r in test if min(r["late"]["gaps"]) <= t]
        result["replay"].append(dict(tau=t, retries=len(flagged),
            missed=sum(min(r["late"]["gaps"])>t and r["late"]["ids"] != r["cold"]["ids"]
                       for r in test)))
    return result


def batch(raw, original):
    groups = raw["batches"]
    keys = {k for b in groups for k in b["keys"]}
    check(len(groups)==75 and len(keys)==600 and not keys.intersection(
        r["key"] for r in original["rows"] if r["group"]=="gsm"), "batch split")
    out = {}
    for a in ("cold", "warm", "early"):
        diff = retry = failed = 0
        for b in groups:
            x = b[a]
            check(len(x["ids"])==len(b["keys"])==8 and
                  x["hits"] == [0 if a=="cold" else b["prefix"]]*8, "batch exposure")
            check(all(1<=len(t)<=8 for t in x["ids"]), "batch length")
            diff += sum(y!=z for y,z in zip(x["ids"], b["cold"]["ids"]))
            retry += len(x["retries"])
            failed += sum(x["ids"][j]!=b["cold"]["ids"][j] for j in x["retries"])
        time = sum(b[a]["ms"] for b in groups)
        out[a] = dict(diff=diff, retries=retry, post_retry_diff=failed, batch_ms=round(time/75, 3),
                      qps=round(600000/time, 3),
                      pct=round(100*(time/sum(b["warm"]["ms"] for b in groups)-1), 3))
        transitions = Counter((w!=c,y!=c) for r in groups for w,y,c in
                              zip(r["warm"]["ids"],r[a]["ids"],r["cold"]["ids"]))
        out[a].update(corrected=transitions[True,False], introduced=transitions[False,True])
        if a != "warm":
            out[a]["ci"] = interval([(0,i,b["warm"]["ms"],b[a]["ms"]) for i,b in enumerate(groups)])
    return out

def retry_check(batches, record):
    rows = record["rows"]
    expected = [i for i,b in enumerate(batches) if b["early"]["retries"]]
    check([r["index"] for r in rows] == expected, "retry sample")
    n = ref_full = ref_sub = changed = full_others = repeated = old = 0
    for r in rows:
        b = batches[r["index"]]
        ix = r["positions"]
        check(ix == b["early"]["retries"], "selection")
        check(len(r["full"]["ids"])==8 and len(r["subset"]["ids"])==len(ix), "retry shape")
        check(not any(r["full"]["hits"]+r["subset"]["hits"]), "not cold")
        full_others += sum(a!=c for a,c in zip(r["full"]["ids"], b["cold"]["ids"]))
        for j,pos in enumerate(ix):
            n += 1
            c, y = b["cold"]["ids"][pos], b["early"]["ids"][pos]
            f, s = r["full"]["ids"][pos], r["subset"]["ids"][j]
            ref_full += f != c
            ref_sub += s != c
            changed += f != s
            repeated += s != y
            old += y != c
    return dict(n=n, batches=len(rows), full_diff=ref_full, subset_diff=ref_sub,
                between=changed, full_all_rows_diff=full_others, subset_vs_first=repeated,
                prior_retry_diff=old,
                cost_ms={k:round(sum(r[k]["ms"] for r in rows), 3) for k in ("subset","full")})


def trace(record):
    arms = ("cold","lru","guard","lease","joint")
    episodes = record["episodes"]
    check(len(episodes)==16, "episodes")
    flat = []
    for i, e in enumerate(episodes):
        n = 14 if i%2 else 6
        check(e["index"]==i and sorted(e["order"])==sorted(arms), "order")
        check(all(len(e[a])==n for a in arms), "episode length")
        for j in range(n):
            r = {a:e[a][j] for a in arms}
            check(r["cold"]["hits"]==0 and all(len(r[a]["ids"])==1 for a in arms), "trace ids")
            check(all(0<=r[a]["hits"]<e["lengths"][j] and r[a]["hits"]%64==0
                      for a in arms), "trace exposure")
            # Each round ends with a hot request. Split mechanism from externalities.
            part = ("setup" if j<2 else "returns" if j in (n//2, n-1) else "competing")
            flat.append(dict(**r, group="busy" if i%2 else "quiet", cluster=i, part=part))
    out = dict(kv_MiB=record["kv_bytes"]/2**20, peak_MiB=round(record["peak"]/2**20, 3),
               reserved_MiB=record["reserved"]/2**20)
    for group in ("busy", "quiet", "all"):
        rows = [r for r in flat if group=="all" or r["group"]==group]
        out[group] = {a: dict(**metrics(rows, a, "lru"),
                              hits=sum(r[a]["hits"] for r in rows)) for a in arms}
    for part in ("setup","returns","competing"):
        rows = [r for r in flat if r["group"] == "busy" and r["part"] == part]
        out[part] = {a:dict(**metrics(rows,a,"lru"),hits=sum(r[a]["hits"] for r in rows))
                     for a in arms}
    return out


def analyze(name):
    original = load(name)
    b, small, large = [load(name,s) for s in ("-batch", "-40", "-64")]
    check(b["tau"]==small["tau"]==large["tau"]==original["tau"], "different thresholds")
    check(small["blocks"]==40 and large["blocks"]==64, "pool size")
    token_bytes = {MODELS[0]:12288, MODELS[1]:23040}[name]
    check(all(t["kv_bytes"]==token_bytes*64*t["blocks"] and t["peak"]>=t["kv_bytes"]
              for t in (large,small)), "KV allocation")
    s = serial(original)
    obs = small["fast"]
    check(len(obs)==108 and len({(r["group"],r["key"]) for r in obs})==108, "matched")
    lookup = {(r["group"],r["key"]):r for r in original["rows"][108:]}
    for r in obs:
        prior = lookup[r["group"],r["key"]]
        r["cluster"] = prior["cluster"]
        check(all(r[a]["hits"]==(0 if a=="cold" else prior["prefix"]) for a in r["order"]), "hits")
    check(len({r["cluster"] for r in obs})==108, "matched cluster")
    fast = {a:metrics(obs,a,"lru") for a in ("cold","lru","fixed","calibrated","joint")}
    for left, right in zip(small["episodes"], large["episodes"]):
        check(left["lengths"]==right["lengths"] and left["order"]==right["order"], "unpaired")
    cross = {}
    for key, parity in [("quiet", (0,)), ("busy", (1,)), ("all", (0,1))]:
        pairs = [(i%2, i, a, b, c, d)
                 for i,(small_ep, large_ep) in enumerate(zip(small["episodes"], large["episodes"]))
                 if i%2 in parity for a,b,c,d in zip(large_ep["lru"],small_ep["joint"],
                                                     large_ep["cold"],small_ep["cold"])]
        cross[key] = dict(pct=round(100*(sum(b["ms"] for _,_,a,b,c,d in pairs)/
                                            sum(a["ms"] for _,_,a,b,c,d in pairs)-1), 3),
                          ci=interval([(g,i,a["ms"],b["ms"]) for g,i,a,b,c,d in pairs]),
                          cold_changed=sum(c["ids"]!=d["ids"] for _,_,a,b,c,d in pairs),
                          large_diff=sum(a["ids"]!=c["ids"] for _,_,a,b,c,d in pairs),
                          small_diff=sum(b["ids"]!=c["ids"] for _,_,a,b,c,d in pairs))
    return dict(serial=s, batch=batch(b, original), small=trace(small), large=trace(large),
                fast=fast, cross=cross, retry=retry_check(b["batches"],load(name,"-retry")))


if __name__ == "__main__":
    summary = {name:analyze(name) for name in MODELS}
    (DATA/"summary.json").write_text(json.dumps(summary, indent=2)+"\n", encoding="utf8")
