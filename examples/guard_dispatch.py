"""Independent raw-trace audit of certificate premises, queue admission and replies."""

import json
import math
from pathlib import Path
from statistics import mean

from .guard_audit import load, require, verify
from .guard_direction import fit_lanes, local_alarm, scores

D = Path("results/dispatch")


def read(name):
    return json.loads((D / (name + ".json")).read_bytes())


def quant(values, p=0.95):
    return sorted(values)[math.ceil(len(values) * p) - 1] if values else 0


def alarm(kind, f, t, e, b):
    g, u, n = f
    if kind == "native":
        return False
    if kind == "envelope":
        return g <= n * e[0] + e[1] or u <= e[2]
    j = ["gap", "pair", "direction"].index(kind)
    return scores(f, b)[j] <= t[j]


def paired(a, b):
    """Paired resampling by four-turn group. Conditional on one machine session."""
    import random

    rng = random.Random(7318)
    require(len(a) == len(b) == 14)
    ratios = []
    for _ in range(5000):
        indices = rng.choices(range(14), k=14)
        ratios.append(
            100 * (sum(a[i] for i in indices) / sum(b[i] for i in indices) - 1)
        )
    return [
        round(z, 2)
        for z in (
            100 * (sum(a) / sum(b) - 1),
            quant(ratios, 0.025),
            quant(ratios, 0.975),
        )
    ]


def historical():
    import hashlib

    src = read("head14")
    require(
        hashlib.sha256((D.parent / "guard/diag.json").read_bytes()).hexdigest()
        == src["trace_sha256"]
    )
    rows = load("diag")["rows"]
    points = []
    for v in src["rows"]:
        r = rows[v["idx"]]
        i = v["lane"]
        p = r["both"]["path"][i]
        require(len(p) == v["step"] and p[-1][0] == v["l2"] and p[-1][2] == v["gap"])
        require(
            r["cold"]["ids"][i][len(p) - 1] == v["cold"]
            and r["both"]["ids"][i][len(p) - 1] == v["hot"]
        )
        require(
            v["distance"] > 0
            and v["radius_floor_if_linear"] == v["gap"] / v["distance"]
        )
        points.append((v["idx"], i))
    require(
        len(set(points))
        == len(points)
        == sum(
            h != c
            for r in rows
            if "both" in r
            for h, c in zip(r["both"]["ids"], r["cold"]["ids"], strict=True)
        )
    )
    return {
        "events": len(points),
        "positive": sum(x["gap"] > 0 for x in src["rows"]),
        "distances": [x["distance"] for x in src["rows"]],
    }


def direction(src, name):
    import gzip
    import hashlib

    if name == "reduced":
        meta = read("reduced")["rows"]
        require(
            src["input_sha256"] == read("reduced")["sha256"]
            and src["token_budget"] == 4096
        )
    else:
        meta = [x for key in (name, "fresh-" + name) for x in load(key)["rows"][:56]]
    keys = [k for x in meta for k in x["keys"]]
    require(len(set(keys)) == len(keys) == (256 if name == "reduced" else 368))
    path = D.parents[1] / "build" / f"guard-dir-{name}.gz"
    if path.exists():
        require(
            hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest()
            == src["input_sha256"]
        )
    rows = [r for r in src["rows"] if "arm" not in r]
    require([r["idx"] for r in rows] == list(range(112)))
    b = src["bound"]
    t = [0.0] * 3
    e = [0.0] * 3
    cases = []
    exceed = [0] * 3
    for j, r in enumerate(rows):
        x = meta[j]
        size = len(x["keys"])
        if not j % 4:
            verify(r["prime"], size, 0)
            continue
        z = r["hot"]
        verify(r["cold"], size, 0)
        verify(z, size, x["l"] - x["s"])
        for key, a, v, feat, c in zip(
            x["keys"],
            r["cold"]["ids"],
            z["ids"],
            z["features"],
            r["cases"],
            strict=True,
        ):
            end = next(
                (k + 1 for k, (i, u) in enumerate(zip(a, v, strict=True)) if i != u), 32
            )
            require(
                end == c["end"]
                and len(feat) == 32
                and all(0 <= g <= u and 0 <= n <= 2 * b for g, u, n in feat)
            )
            f = feat[end - 1]
            if a != v:
                require(alarm("envelope", f, t, c["last"], b))
                if j < 56:
                    t = list(map(max, t, scores(f, b)))
            if j < 56:
                e = list(map(max, e, c["maxima"]))
            else:
                for i, y in enumerate(c["maxima"]):
                    exceed[i] += int(y > e[i])
                if a != v:
                    cases.append(
                        {
                            "key": key,
                            "length": x["l"],
                            "step": end,
                            "feature": f,
                            "last": c["last"],
                        }
                    )
    require(t == src["thresholds"] and e == src["envelope"])
    stats = {}
    rules = ["native", "gap", "pair", "direction", "envelope"]
    if name == "reduced":
        rules.append("projection")
    for k in rules:
        criterion = "envelope" if k == "projection" else k
        limit = src["projection"] if k == "projection" else e
        arms = [x for x in src["rows"] if x.get("arm") == k]
        if k != "pair":
            require([x["idx"] for x in arms] == list(range(56, 112, 4)))
        failures = []
        new = []
        missed = []
        unsafe = []
        triggers = fp = 0
        times = []
        peaks = []
        for g in range(14):
            start = 56 + g * 4
            if arms:
                first = arms[g]["prime"]
                verify(first, len(meta[start]["keys"]), 0)
                require(
                    first["ids"] == rows[start]["prime"]["ids"]
                    and len(arms[g]["batch"]) == 3
                )
                ms = first["ms"]
                peaks.append(first["peak"])
            for lane in range(3):
                j = start + lane + 1
                r = rows[j]
                cold = r["cold"]["ids"]
                hot = r["hot"]["ids"]
                fire = any(
                    alarm(criterion, f, t, limit, b)
                    for group in r["hot"]["features"]
                    for f in group
                )
                triggers += int(fire)
                fp += int(fire and cold == hot)
                if (
                    not fire
                    and k == "envelope"
                    and any(
                        any(x > limit for x, limit in zip(c["maxima"], e, strict=True))
                        for c in r["cases"]
                    )
                ):
                    unsafe.append(j)
                if (
                    not fire
                    and k == "projection"
                    and any(
                        signed > d * limit[0] or residual > limit[1] or tail > limit[2]
                        for c, f in zip(r["cases"], r["hot"]["features"], strict=True)
                        for (_, residual, _, signed, tail), (_, _, d) in zip(
                            c["steps"], f[: c["end"]], strict=True
                        )
                    )
                ):
                    unsafe.append(j)
                final = cold if fire else hot
                if arms:
                    item = arms[g]["batch"][lane]
                    d = item["draft"]
                    v = item["retry"]
                    verify(d, len(hot), meta[j]["l"] - meta[j]["s"])
                    require(d["ids"] == hot and bool(v) == fire)
                    if k in ("direction", "envelope", "projection"):
                        require(d["features"] == r["hot"]["features"])
                    if k == "gap":
                        require(d["gap"] == r["hot"]["gap"])
                    ms += d["ms"] + item["check_ms"]
                    peaks.append(d["peak"])
                    if v:
                        verify(v, len(hot), 0)
                        final = v["ids"]
                        ms += v["ms"]
                        peaks.append(v["peak"])
                for key, h, c, z in zip(meta[j]["keys"], hot, cold, final, strict=True):
                    if z != c:
                        failures.append(key)
                    if h == c and z != c:
                        new.append(key)
                    if not fire and h != c:
                        missed.append(key)
            if arms:
                times.append(round(ms, 4))
        rejected_rows = sum(
            any(alarm(criterion, f, t, limit, b) for f in line)
            for r in rows[56:]
            if "hot" in r
            for line in r["hot"]["features"]
        )
        stats[k] = {
            "rejected_rows": rejected_rows,
            "triggers": triggers,
            "false": fp,
            "errors": failures,
            "introduced": new,
            "missed": missed,
            "accepted_outside_envelope": unsafe,
            "group_ms": times,
            "total_s": round(sum(times) / 1000, 3) if times else None,
            "peak": round(max(peaks), 3) if peaks else None,
        }
    for arm in rules[1:]:
        if arm == "pair":
            continue
        stats[arm]["overhead_interval_pct"] = paired(
            stats[arm]["group_ms"], stats["native"]["group_ms"]
        )
    return {
        "thresholds": t,
        "calibrated_envelope": e,
        "test_exceed_rows": exceed,
        "first_flips": cases,
        "arms": stats,
    }


def service(src, base=None, cohort="next"):
    meta = read(cohort)
    limit = src.get("risk_threshold", 1 / 64)
    small = "Smol" in src["model"]
    require(
        src["input_sha256"] == (read(cohort + "-smol") if small else meta)["sha256"]
    )
    ids = [k for r in meta["rows"] for k in r["keys"]]
    old = [
        k
        for a in (
            load("qa"),
            json.loads((D.parent / "rowtest/rowqa.json").read_bytes()),
        )
        for r in a["rows"]
        for k in r["keys"]
    ]
    if cohort == "serve22":
        old.extend(k for r in read("audit")["rows"] for k in r["keys"])
    if cohort in ("audit", "serve22"):
        old.extend(k for r in read("hold")["rows"] for k in r["keys"])
    if cohort in ("hold", "audit", "serve22"):
        old.extend(k for r in read("next")["rows"] for k in r["keys"])
    require(len(set(ids)) == 160 and not set(ids).intersection(old))
    blocks = src["blocks"]
    reps = 1 + int(src["reverse"])
    order = src["arms"]
    runs = src["rows"]
    require(len(runs) == blocks * len(order) * reps)
    refs = {}
    for block in range(blocks):
        visits = [x for x in runs if x["block"] == block]
        names = [x["arm"] for x in visits]
        require(
            sorted(names) == sorted(order * reps)
            and (reps == 1 or names == names[::-1])
        )
        for x in visits:
            require(
                len(x["clients"]) == len(x["final"]) == 80 and len(x["drafts"]) == 20
            )
            require(refs.setdefault((block, x["arm"]), x["final"]) == x["final"])
    cold = {b: refs[b, "cold"] for b in range(blocks)}
    ordinary = {b: refs[b, "native"] for b in range(blocks)}
    default = (
        cold
        if not base
        else {r["block"]: r["final"] for r in base["rows"] if r["arm"] == "cold"}
    )
    out = {k: [] for k in order}
    for n, r in enumerate(runs):
        b = r["block"]
        k = r["arm"]
        require(n == r["idx"])
        selected = []
        ready = {}
        peak = []
        calls = 0
        final = {}
        sent = [s for s, t in r["clients"]]
        lat = [t - s for s, t in r["clients"]]
        require(min(lat) > 0)
        for j, x in enumerate(r["drafts"]):
            h = 256 if j % 4 and k != "cold" else 0
            d = x["draft"]
            ret = x.get("retry")
            require(
                x["idx"] == b * 20 + j
                and max(sent[4 * j : 4 * j + 4]) <= x["start"] <= x["ready"]
            )
            verify(d, 4, h, d["steps"] - 1 if d.get("halted") else 32)
            peak.append(d["peak"])
            if h and k == "early":
                require(bool(ret) == d["halted"] == (d["gap"] <= limit))
            else:
                require(not ret)
            if ret:
                calls += 1
                verify(ret, 4, 0)
                peak.append(ret["peak"])
            for i in range(4):
                a = 4 * j + i
                ref = (cold if k == "cold" else ordinary)[b][a]
                if h and k in ("od", "down", "total"):
                    expected = (30 if small else 24) * {
                        "down": 1,
                        "od": 2,
                        "total": 4,
                    }[k]
                    require(d["visits"] == d["patches"] == expected)
                else:
                    require(d["ids"][i] == ref[: len(d["ids"][i])])
                if (
                    h
                    and k.startswith(("p", "a", "l"))
                    and min(d["row_gaps"][i]) <= limit
                ):
                    selected.append(a)
                    ready[a] = x["ready"]
                else:
                    final[a] = (ret or d)["ids"][i]
        pending = []
        wait = []
        for v in r["retries"]:
            calls += 1
            retry = v["call"]
            verify(retry, 4, 0)
            peak.append(retry["peak"])
            require(1 <= len(v["jobs"]) <= 4)
            slots = (
                [a % 4 for a in v["jobs"]]
                if k.startswith("l")
                else list(range(len(v["jobs"])))
            )
            require(
                len(set(slots)) == len(slots)
                and v.get("slots", list(range(len(v["jobs"])))) == slots
            )
            for i, (a, w) in enumerate(zip(v["jobs"], v["wait"], strict=True)):
                require(
                    w >= 0
                    and abs(v["start"] - ready[a] - w) < 1e-5
                    and v["start"] <= r["clients"][a][1]
                )
                pending.append(a)
                final[a] = retry["ids"][slots[i]]
                wait.append(w)
        if k.startswith("l"):
            require(sorted(pending) == selected)
            for lane in range(4):
                require(
                    [a for a in pending if a % 4 == lane]
                    == [a for a in selected if a % 4 == lane]
                )
        else:
            require(pending == selected)
        require([final[a] for a in range(80)] == r["final"])
        budget = int(k[1:]) if k.startswith(("p", "a", "l")) else 0
        out[k].append(
            {
                "p95": quant(lat),
                "p99": quant(lat, 0.99),
                "mean": mean(lat),
                "span": max(v[1] for v in r["clients"]),
                "peak": max(peak),
                "calls": calls,
                "size": len(wait),
                "over": sum(x > budget for x in wait),
                "wait95": quant(wait),
                "waitmax": max(wait, default=0),
            }
        )
    result = {}
    for k, vs in out.items():
        err = []
        changed = []
        introduced = []
        for b in range(blocks):
            for i, z in enumerate(refs[b, k]):
                key = ids[80 * b + i]
                if z != cold[b][i]:
                    err.append(key)
                    if ordinary[b][i] == cold[b][i]:
                        introduced.append(key)
                if z != default[b][i]:
                    changed.append(key)
        result[k] = {
            **{metric: round(mean(v[metric] for v in vs), 3) for metric in vs[0]},
            "errors": err,
            "introduced": introduced,
            "vs_default": changed,
            "visits": vs,
        }
    return result


def transfer(src, first):
    ref = load("test-wide")
    require(
        all(
            src[k] == ref[k]
            for k in ("input_sha256", "gpu", "version", "torch", "model")
        )
    )
    require(all(src[k] == first[k] for k in ("thresholds", "bound", "envelope")))
    limits = fit_lanes(first)
    require(src["limits"] == limits)
    byarm = {
        k: [r for r in src["rows"] if r["arm"] == k]
        for k in ("native", "direction", "local")
    }
    require(
        all([r["idx"] for r in rs] == list(range(56, 112)) for rs in byarm.values())
    )
    perf = {}
    meta = load("fresh-wide")["rows"]
    for k, rs in byarm.items():
        times = []
        peak = []
        wrong = []
        for v in rs:
            j = v["idx"]
            x = meta[j]
            size = len(x["keys"])
            if j % 4 == 0:
                verify(v["prime"], size, 0)
                times.append(v["prime"]["ms"])
                peak.append(v["prime"]["peak"])
                continue
            d = v["hot"]
            verify(d, size, x["l"] - x["s"])
            require(d["ids"] == ref["rows"][j]["native"]["final"])
            times[-1] += d["ms"] + v["check_ms"]
            peak.append(d["peak"])
            if k == "local":
                require(d["features"] == byarm["direction"][j - 56]["hot"]["features"])
                require(bool(v["retry"]) == local_alarm(d, limits, src["bound"]))
            if k == "native":
                require(not v["retry"])
            if v["retry"]:
                verify(v["retry"], size, 0)
                times[-1] += v["retry"]["ms"]
                peak.append(v["retry"]["peak"])
            wrong.extend(
                key
                for key, z, c in zip(
                    x["keys"],
                    (v["retry"] or d)["ids"],
                    ref["rows"][j]["cold"]["final"],
                    strict=True,
                )
                if z != c
            )
        perf[k] = {
            "total_s": round(sum(times) / 1000, 3),
            "group_ms": times,
            "peak": max(peak),
            "errors": wrong,
        }
    for k in ("direction", "local"):
        perf[k]["overhead_interval_pct"] = paired(
            perf[k]["group_ms"], perf["native"]["group_ms"]
        )
    t, e, b = src["thresholds"], src["envelope"], src["bound"]
    meta = load("fresh-wide")["rows"]
    policies = ["gap", "pair", "direction", "envelope", "local"]
    stats = {k: {"triggers": 0, "false": 0, "missed": []} for k in policies}
    cases = []
    failures = []
    for r in byarm["direction"]:
        j = r["idx"]
        x = meta[j]
        size = len(x["keys"])
        if not j % 4:
            verify(r["prime"], size, 0)
            continue
        d = r["hot"]
        verify(d, size, x["l"] - x["s"])
        cold = ref["rows"][j]["cold"]["final"]
        hot = d["ids"]
        require(hot == ref["rows"][j]["native"]["final"])
        flags = {
            k: local_alarm(d, limits, b)
            if k == "local"
            else any(alarm(k, f, t, e, b) for row in d["features"] for f in row)
            for k in policies
        }
        require(flags["direction"] == bool(r["retry"]))
        if r["retry"]:
            verify(r["retry"], size, 0)
        final = (r["retry"] or d)["ids"]
        for k in policies:
            stats[k]["triggers"] += int(flags[k])
            stats[k]["false"] += int(flags[k] and hot == cold)
        for key, h, c, f, z in zip(
            x["keys"], hot, cold, d["features"], final, strict=True
        ):
            require(len(f) == 32)
            if z != c:
                failures.append(key)
            if h != c:
                step = next(
                    i for i, (v, w) in enumerate(zip(h, c, strict=True)) if v != w
                )
                cases.append(
                    {
                        "key": key,
                        "step": step + 1,
                        "length": x["l"],
                        "feature": f[step],
                        "own_alarm": alarm("direction", f[step], t, e, b),
                    }
                )
                for k in policies:
                    if not flags[k]:
                        stats[k]["missed"].append(key)
    return {"stats": stats, "cases": cases, "final_errors": failures, "perf": perf}


def trial(src, first):
    ids = read("trial-wide")
    meta = ids["rows"]
    require(src["input_sha256"] == ids["sha256"])
    require(
        all(
            src[k] == first[k]
            for k in ("gpu", "model", "torch", "version", "thresholds", "bound")
        )
    )
    old = {
        k for n in ("wide", "fresh-wide") for r in load(n)["rows"] for k in r["keys"]
    }
    keys = {k for r in meta for k in r["keys"]}
    require(len(keys) == 184 and not old.intersection(keys))
    limits = fit_lanes(first)
    require(limits == src["limits"])
    t = src["thresholds"]
    bound = src["bound"]
    conservative = {key: (v + 2 * t[2]) / 3 for key, v in limits.items()}
    byarm = {
        k: [x for x in src["rows"] if x["arm"] == k]
        for k in ("cold", "native", "gap", "direction", "local", "pooled")
    }
    require(
        len(src["rows"]) == 336
        and all([r["idx"] for r in a] == list(range(56)) for a in byarm.values())
    )
    cases = []
    result = {}
    for k, arm in byarm.items():
        times = []
        peak = []
        triggers = redundant = 0
        wrong = []
        introduced = []
        for j, r in enumerate(arm):
            x = meta[j]
            size = len(x["keys"])
            if not j % 4:
                verify(r["prime"], size, 0)
                require(r["prime"]["ids"] == byarm["cold"][j]["prime"]["ids"])
                times.append(r["prime"]["ms"])
                peak.append(r["prime"]["peak"])
                continue
            d = r["hot"]
            v = r["retry"]
            verify(d, size, 0 if k == "cold" else x["l"] - x["s"])
            cold = byarm["cold"][j]["hot"]["ids"]
            hot = byarm["native"][j]["hot"]["ids"]
            require(d["ids"] == (cold if k == "cold" else hot))
            actual = byarm["direction"][j]["hot"]
            if k in ("direction", "local", "pooled"):
                require(d["features"] == actual["features"])
            if k == "gap":
                require(d["gap"] == actual["gap"])
            fire = False
            if k == "gap":
                fire = d["gap"] <= t[0]
            if k == "direction":
                fire = any(
                    scores(f, bound)[2] <= t[2] for line in d["features"] for f in line
                )
            if k in ("local", "pooled"):
                fire = local_alarm(d, limits if k == "local" else conservative, bound)
            require(fire == bool(v))
            times[-1] += d["ms"] + r["check_ms"]
            peak.append(d["peak"])
            if v:
                verify(v, size, 0)
                peak.append(v["peak"])
                times[-1] += v["ms"]
                triggers += 1
                redundant += int(cold == hot)
            for key, h, c, z, line in zip(
                x["keys"], hot, cold, (v or d)["ids"], actual["features"], strict=True
            ):
                if k == "native" and h != c:
                    step = next(
                        i for i, (a, b) in enumerate(zip(h, c, strict=True)) if a != b
                    )
                    cases.append(
                        {
                            "key": key,
                            "length": x["l"],
                            "step": step + 1,
                            "feature": line[step],
                        }
                    )
                if z != c:
                    wrong.append(key)
                    if h == c:
                        introduced.append(key)
        result[k] = {
            "triggers": triggers,
            "redundant": redundant,
            "errors": wrong,
            "introduced": introduced,
            "total_s": round(sum(times) / 1000, 3),
            "group_ms": times,
            "peak": round(max(peak), 3),
        }
    for k, v in result.items():
        v["overhead_interval_pct"] = paired(v["group_ms"], result["native"]["group_ms"])
    return {"first": cases, "arms": result}


def summary():
    return {
        "archive14": historical(),
        "trial": trial(read("trial"), read("dir-q")),
        "transfer": transfer(read("tail"), read("dir-q")),
        "direction": {
            m: direction(read("dir-" + m), a)
            for m, a in (("q", "wide"), ("s", "small"))
        },
        "service": {
            k: service(
                read(k), read("queue") if k in ("bi", "short", "reserve") else None
            )
            for k in ("queue", "bi", "short", "smol", "reserve")
        },
    }


if __name__ == "__main__":
    (D / "summary.json").write_bytes((json.dumps(summary(), indent=2) + "\n").encode())
