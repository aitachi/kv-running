"""Independent, CPU-only checks of traces, timing denominators and risk bounds."""

import json
import random
from pathlib import Path
from statistics import mean

from .lt_audit import require
from .probe_audit import errors
from .turn_audit import effect

D = Path(__file__).resolve().parents[1] / "results" / "guard"


def load(name):
    return json.loads((D / (name + ".json")).read_text())


def records(name, meta):
    ref = load(meta)
    run = load(name)
    require(run["input_sha256"] == ref["sha256"])
    return run["rows"], ref["rows"]


def verify(c, b, h, n=32):
    require(c["ms"] > 0 and c["peak"] > 0)
    require(c["hit"] == h and c["actual_hits"] == [h] * b)
    require(len(c["ids"]) == b and all(len(x) == n for x in c["ids"]))


def audit_call(x, k, t, native, cfg=None):
    b = len(t["keys"])
    h = t["l"] - t["s"] if t["turn"] and k != "cold" else 0
    d = x["draft"]
    r = x["retry"]
    m = 32
    if h and k in ("adaptive", "select"):
        if any(cfg["active"][str(t["l"])]):
            m = d["steps"] - int(d["halted"])
            require(0 <= m <= 32 and bool(r) == d["halted"] == (m < 32))
            require(not r or d["gap"] <= cfg["limit"])
        else:
            require(r is None and d["gap"] is None)
        require(d["ids"] == [a[:m] for a in native])
    elif h and k in ("early", "reuse", "lane"):
        m = d["steps"] - int(d["halted"])
        require(0 <= m <= 32 and bool(r) == d["halted"] and (m < 32) == bool(r))
        require(d["gap"] >= 0 and (not r or d["gap"] == 0))
        require(d["ids"] == [ids[:m] for ids in native])
    elif h and k == "late":
        require(d["ids"] == native and bool(r) == (d["gap"] == 0))
    else:
        require(r is None)
    verify(d, b, h, m)
    require(bool(d["patches"]) == bool(h and k == "pack"))
    if r:
        warm = k in ("reuse", "lane", "select")
        verify(r, b, h if warm else 0)
        require(bool(r["patches"]) == warm)
    require(x["final"] == (r or d)["ids"])
    return d["ms"] + (r["ms"] if r else 0), max(d["peak"], r["peak"] if r else 0)


def paired(a, b):
    rng = random.Random(1517)

    def sample(idx):
        return effect(sum(a[i] for i in idx), sum(b[i] for i in idx))

    sims = sorted(sample(rng.choices(range(len(a)), k=len(a))) for _ in range(4000))
    return [sample(range(len(a))), sims[99], sims[3899]]


def audit(name, meta):
    rows, data = records(name, meta)
    if name == "hold14":
        data = data[:56]
    arms = rows[0]["order"]
    cfg = None
    if "adaptive" in arms:
        from .guard_bound import active

        cfg = load(name)["mask"]
        require(
            cfg
            == active(
                load("diag" if name == "hold14" else name.replace("test-", "diag-")),
                data,
            )
        )
    require(len(rows) == len(data))
    out = {}
    for k in arms:
        times = []
        peaks = []
        draft = retry = redundant = 0
        failed = []
        triggered = []
        lost = []
        cnt = {"tp": 0, "fp": 0, "tn": 0, "fn": 0}
        for j, (r, t) in enumerate(zip(rows, data, strict=True)):
            require(
                j == r["idx"]
                and j % 4 == t["turn"]
                and j // 4 == t["group"]
                and sorted(r["order"]) == sorted(arms)
            )
            native = r["native"]["final"]
            cold = r["cold"]["final"]
            x = r[k]
            ms, peak = audit_call(x, k, t, native, cfg)
            times.append(ms)
            peaks.append(peak)
            draft += x["draft"]["ms"]
            bad = errors(t, x["final"], cold)
            failed.extend(bad)
            if not t["turn"]:
                require(not bad)
                continue
            positive = native != cold
            retrying = x["retry"] is not None
            cnt[
                ("t" if positive == retrying else "f") + ("p" if retrying else "n")
            ] += 1
            if retrying:
                retry += x["retry"]["ms"]
                if not positive:
                    redundant += x["retry"]["ms"]
                triggered.append([j, x["draft"].get("steps", 32), positive])
                if k in ("reuse", "lane", "select"):
                    require(x["final"] == r["pack"]["final"])
                    if k == "select":
                        require(
                            r["adaptive"]["retry"]
                            and r["adaptive"]["draft"]["steps"] == x["draft"]["steps"]
                        )
                else:
                    require(x["final"] == cold)
            if k in ("reuse", "early"):
                require(retrying == bool(r["late"]["retry"]))
            if bad:
                lost.append([j, bad])
        out[k] = {
            "ms": round(sum(times), 3),
            "draft_ms": round(draft, 3),
            "retry_ms": round(retry, 3),
            "unnecessary_ms": round(redundant, 3),
            "errors": failed,
            "cases": lost,
            "peak": round(max(peaks), 2),
            "triggered": triggered,
            "confusion": cnt
            if k in ("early", "late", "reuse", "lane", "adaptive", "select")
            else None,
            "groups": [sum(times[i : i + 4]) for i in range(0, len(times), 4)],
        }
    for k, v in out.items():
        for ref in ("native", "late"):
            if ref in arms:
                v["vs_" + ref] = paired(v["groups"], out[ref]["groups"])
    return out


def service(name, meta, base=None):
    rows, data = records(name, meta)
    cfg = load(name).get("mask")
    require(len(rows) == 16)
    runs = {}
    for i, r in enumerate(rows):
        require(i == r["idx"] and len(r["clients"]) == 80)
        for j, g in enumerate(r["groups"]):
            idx = (i // 8) * 20 + j
            require(idx == g["idx"])
            key = (idx, r["arm"])
            if key in runs:
                require(g["final"] == runs[key]["final"])
            runs[key] = g
        require(len(r["groups"]) == 20)
    report = {}
    for r in rows:
        k = r["arm"]
        errors_here = []
        n = peak = fp = 0
        for x in r["groups"]:
            j = x["idx"]
            if base:
                native = base[j]["native"]["final"]
                cold = base[j]["cold"]["final"]
                require(x["final"] == base[j][k]["final"])
            else:
                native = runs[j, "native"]["final"]
                cold = runs[j, "cold"]["final"]
            _, mx = audit_call(x, k, data[j], native, cfg)
            peak = max(peak, mx)
            fp += int(bool(x["retry"]) and native == cold)
            n += bool(x["retry"])
            errors_here.extend(errors(data[j], x["final"], cold))
        c = r["clients"]
        lat = sorted(b - a for a, b in c)
        require(lat[0] > 0)
        report.setdefault(k, []).append(
            {
                "errors": errors_here,
                "p95": lat[75],
                "end": max(b for a, b in c),
                "triggers": n,
                "peak": peak,
                "fp": fp,
            }
        )
    require(len(report) == 4 and all(len(v) == 4 for v in report.values()))
    return {
        k: {
            "errors": sorted({q for x in v for q in x["errors"]}),
            "p95": round(mean(x["p95"] for x in v), 3),
            "runs": [round(x["p95"], 3) for x in v],
            "peak": round(max(x["peak"] for x in v), 3),
            "fp": sum(x["fp"] for x in v) // 2,
            "span": round(mean(x["end"] for x in v), 3),
            "triggers": sum(x["triggers"] for x in v) // 2,
        }
        for k, v in report.items()
    }


def invariant(name, meta, base):
    a = audit(name, meta)
    for k in ("native", "cold"):
        a[k]["original_errors"] = [
            q
            for x, y, t in zip(
                load(name)["rows"], load(base)["rows"], load(meta)["rows"], strict=True
            )
            for q in errors(t, x[k]["final"], y["cold"]["final"])
        ]
        a[k]["vs_default"] = effect(
            a[k]["ms"], sum(y["native"]["draft"]["ms"] for y in load(base)["rows"])
        )
    return a


def bounds(dname, bname, meta, engine):
    from .guard_bound import calibrate
    from .lt_audit import metrics

    d, t = records(dname, meta)
    ref = load(engine)["rows"]
    b, _ = records(bname, meta)
    require(len(d) == 112 and len(b) == 56)
    cfg = calibrate(d[:56], load(dname)["head_l1"])
    require(cfg == load(bname)["calibration"])
    joint = cfg["joint"]
    out = {"limits": cfg, "groups_outside": [], "bad": [], "equal_lanes": {}}
    all_reuse = []
    joint_steps = 0
    analytic_steps = 0
    for j, (x, m) in enumerate(zip(d, t, strict=True)):
        require(j == x["idx"])
        n = len(m["keys"])
        if j % 4 == 0:
            verify(x["prime"], n, 0)
            require(x["prime"]["ids"] == ref[j]["cold"]["final"])
            continue
        verify(x["cold"], n, 0)
        verify(x["both"], n, m["l"] - m["s"])
        require(
            x["both"]["ids"] == ref[j]["native"]["final"]
            and x["cold"]["ids"] == ref[j]["cold"]["final"]
        )
        for i, (p, a, h) in enumerate(
            zip(x["both"]["path"], x["cold"]["ids"], x["both"]["ids"], strict=True)
        ):
            if a != h:
                out["bad"].append([j, i, m["keys"][i], len(p), p[-1][2]])
            if j < 56:
                continue
            key = f"{m['l']}/{i}"
            eq = out["equal_lanes"].setdefault(key, [0, 0])
            eq[0] += int(all(v[1] == v[4] == 0 for v in p))
            eq[1] += 1
            for v in p:
                if (
                    max(v[1], v[3], 2 * v[4]) > joint
                    and j // 4 not in out["groups_outside"]
                ):
                    out["groups_outside"].append(j // 4)
                joint_steps += v[2] > joint
                analytic_steps += v[2] > cfg["ideal_head"]
        if j >= 56:
            all_reuse.append(x)
    out.update(
        paths=metrics(all_reuse), joint_steps=joint_steps, ideal_steps=analytic_steps
    )
    stats = {}
    for k in ("native", "early", "decision", "joint"):
        ms = []
        fails = []
        nr = fp = nn = 0
        peak = 0
        limit = cfg.get(k, 0)
        for x in b:
            j = x["idx"]
            y = x[k]
            draft = y["draft"]
            retry = y["retry"]
            n = len(t[j]["keys"])
            native = ref[j]["native"]["final"]
            cold = ref[j]["cold"]["final"]
            h = t[j]["l"] - t[j]["s"] if j % 4 else 0
            m = 32
            if h and k != "native":
                p = d[j]["both"]["path"]
                first = min(
                    (u + 1 for path in p for u, v in enumerate(path) if v[2] <= limit),
                    default=None,
                )
                if first is not None:
                    require(first == draft["steps"] and retry is not None)
                # A signal after the first divergence lies outside the common-history trace.
                require(bool(retry) == draft["halted"] == (draft["gap"] <= limit))
                m = draft["steps"] - int(bool(retry))
                require(m < 32 if retry else m == 32)
            else:
                require(retry is None)
            verify(draft, n, h, m)
            require(draft["ids"] == [ids[:m] for ids in native])
            require(y["final"] == (retry or draft)["ids"])
            if retry:
                verify(retry, n, 0)
                require(retry["ids"] == cold)
                nr += 1
                fp += int(cold == native)
            if h:
                nn += int(cold != native)
            fails.extend(errors(t[j], y["final"], cold))
            ms.append(draft["ms"] + (retry["ms"] if retry else 0))
            peak = max(peak, draft["peak"], retry["peak"] if retry else 0)
        stats[k] = {
            "ms": round(sum(ms), 3),
            "peak": round(peak, 2),
            "retries": nr,
            "fp": fp,
            "positives": nn,
            "errors": fails,
        }
    out["runtime"] = stats
    return out


def interventions(name, base, meta):
    rows, t = records(name, meta)
    ref = load(base)["rows"]
    want = [j for j, x in enumerate(ref) if x["early"]["retry"]]
    if name == "miss":
        want = [
            j
            for j, x in enumerate(ref)
            if not x["early"]["retry"] and x["native"]["final"] != x["cold"]["final"]
        ]
    require([x["idx"] for x in rows] == want)
    out = {}
    for x in rows:
        j = x["idx"]
        b = len(t[j]["keys"])
        verify(x["prime"], b, 0)
        require(x["prime"]["ids"] == ref[j - j % 4]["cold"]["final"])
        for k in x["order"]:
            v = x[k]
            verify(v, b, t[j]["l"] - t[j]["s"])
            if k in ("native", "pack"):
                require(v["ids"] == ref[j][k]["final"])
            r = out.setdefault(k, {"errors": [], "ms": 0, "peak": 0})
            r["errors"].extend(errors(t[j], v["ids"], ref[j]["cold"]["final"]))
            r["ms"] += v["ms"]
            r["peak"] = max(v["peak"], r["peak"])
    for v in out.values():
        v["introduced"] = sorted(set(v["errors"]) - set(out["native"]["errors"]))
        v["fixed"] = sorted(set(out["native"]["errors"]) - set(v["errors"]))
    return {"batches": len(want), "results": out}


def big():
    from .lt_audit import metrics

    rows, t = records("big", "wide")
    require([r["idx"] for r in rows] == [0, 1, 4, 5, 40, 41, 44, 45])
    out = []
    for x in rows:
        m = t[x["idx"]]
        b = len(m["keys"])
        if "prime" in x:
            verify(x["prime"], b, 0)
            continue
        h = m["l"] - m["s"]
        for k in ("both", "cold", "packed"):
            verify(x[k], b, 0 if k == "cold" else h)
        d = x["early"]
        n = d["steps"] - int(d["halted"])
        verify(d, b, h, n)
        require(d["ids"] == [a[:n] for a in x["both"]["ids"]])
        out.append(
            {
                "length": m["l"],
                "batch": b,
                "native": errors(m, x["both"]["ids"], x["cold"]["ids"]),
                "packed": errors(m, x["packed"]["ids"], x["cold"]["ids"]),
                "stop": d["steps"] if d["halted"] else None,
                "path": metrics([x]),
            }
        )
    return out


def batch_invariant_awq():
    rows, t = records("bi14", "wide")
    ref = load("new")["rows"]
    require(
        [x["idx"] for x in rows] == [j for j in range(48) if j // 4 in (0, 1, 10, 11)]
    )
    v = {}
    for arm in ("cold", "native"):
        errs = []
        own = []
        total = default = 0
        for x in rows:
            j = x["idx"]
            y = x[arm]
            default += ref[j]["native"]["draft"]["ms"]
            total += audit_call(y, arm, t[j], x["native"]["final"])[0]
            errs.extend(errors(t[j], y["final"], ref[j]["cold"]["final"]))
            own.extend(errors(t[j], y["final"], x["cold"]["final"]))
        v[arm] = {
            "errors": own,
            "original_errors": errs,
            "ms": round(total, 3),
            "vs_default": effect(total, default),
        }
    return v


def check_pool(name, orig):
    def joined(f):
        return {(r["arm"], x["idx"]): x for r in load(f)["rows"] for x in r["groups"]}

    a = joined(name)
    b = joined(orig)
    return {
        k: sum(
            x != y
            for j in range(40)
            for x, y in zip(a[k, j]["final"], b[k, j]["final"], strict=True)
        )
        for k in ("native", "cold", "early")
    }


def summary():
    keys = lambda m: [k for r in load(m)["rows"] for k in r["keys"]]
    previous = set(
        keys("../turns/inputs") + keys("../probes/inputs") + keys("../slots/inputs")
    )
    for m in ("", "fresh-"):
        ks = keys(m + "wide")
        require(
            len(ks) == len(set(ks)) == 368
            and ks == keys(m + "small")
            and previous.isdisjoint(ks)
        )
        previous.update(ks)
    require(len(set(keys("qa"))) == 160)
    result = {
        "screen": {},
        "bounds": {},
        "bi": {},
        "service": {},
        "layers": {},
        "pool_mismatch": {},
    }
    for m in ("small", "wide"):
        result["screen"][m] = audit("engine-" + m, m)
        result["bi"][m] = invariant("bi-" + m, m, "engine-" + m)
        result["bounds"][m] = bounds("diag-" + m, "bound-" + m, m, "engine-" + m)
        result["screen"]["test-" + m] = audit("test-" + m, "fresh-" + m)
    for name, meta in (
        ("old", "../probes/inputs"),
        ("new", "wide"),
        ("hold14", "fresh-wide"),
    ):
        result["screen"][name] = audit(name, meta)
    for k, m, f in (("layer", "old", "../probes/inputs"), ("layer2", "new", "wide")):
        result["layers"][k] = interventions(k, m, f)
    result["layers"]["miss"] = interventions("miss", "new", "wide")
    result["bounds"]["new"] = bounds("diag", "bound14", "wide", "new")
    result["service"]["http"] = service("http", "../probes/inputs", load("old")["rows"])
    for k in ("qa05", "qa14", "full", "fit", "full14", "fit14"):
        result["service"][k] = service(k, "qa")
        if k.startswith(("fit", "full")):
            result["pool_mismatch"][k] = check_pool(k, "qa14" if "14" in k else "qa05")
    result["big"] = big()
    result["bi"]["awq"] = batch_invariant_awq()
    return result


if __name__ == "__main__":
    (D / "summary.json").write_bytes((json.dumps(summary(), indent=2) + "\n").encode())
