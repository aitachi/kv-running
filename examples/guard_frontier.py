"""Finite-trace lower bounds for buffered gates and matched loopback interventions."""

import json
import math
from pathlib import Path
from statistics import mean

from .guard_audit import errors, load, records, require, verify
from .turn_audit import effect

D = Path(__file__).resolve().parents[1] / "results/frontier"


def frontier(events):
    require(bool(events) and all(math.isfinite(g) and g >= 0 for g, b in events))
    pos = [g for g, b in events if b]
    neg = [g for g, b in events if not b]
    thresholds = [-1] + sorted({g for g, _ in events})
    curve = [(t, sum(g <= t for g in neg), sum(g > t for g in pos)) for t in thresholds]
    limit, fp, _ = next(r for r in curve if not r[2])
    tied = sum(g in set(pos) for g in neg)
    require(tied <= fp)
    return {
        "positive": len(pos),
        "negative": len(neg),
        "limit": limit,
        "fp": fp,
        "collision": tied,
        "curve": [list(r) for r in curve],
    }


def trade(name, meta):
    rows, t = records(name, meta)
    require(len(rows) == (56 if name == "hold14" else 112))
    groups = {}
    ev = []
    for j, x in enumerate(rows):
        if not j % 4:
            continue
        d = x["late"]["draft"]
        require(d["ids"] == x["native"]["final"])
        gap = d["gap"]
        b = d["ids"] != x["cold"]["final"]
        ev.append((gap, b))
        groups.setdefault(str(t[j]["l"]), []).append((gap, b))
    a = frontier(ev)
    a["lengths"] = {k: frontier(v) for k, v in groups.items()}
    a["shape_fp"] = sum(v["fp"] for v in a["lengths"].values())
    a["shape_collision"] = sum(v["collision"] for v in a["lengths"].values())
    require(a["shape_fp"] <= a["fp"])
    return a


def replay(src):
    ref = load("qa05")
    require(
        all(
            src[k] == ref[k]
            for k in ("gpu", "version", "input_sha256", "model", "torch")
        )
    )
    ids = {(r["arm"], x["idx"]): x["final"] for r in ref["rows"] for x in r["groups"]}
    positives = {j for j in range(40) if ids["cold", j] != ids["native", j]}
    require(src["positive_batches"] == sorted(positives))
    out = {}
    gaps = {}
    require(len(src["rows"]) == 16)
    for start in (0, 8):
        order = [r["arm"] for r in src["rows"][start : start + 8]]
        require(len(set(order[:4])) == 4 and order == order[::-1])
    for i, r in enumerate(src["rows"]):
        k = r["arm"]
        start = i // 8 * 20
        require(
            r["idx"] == i
            and [x["idx"] for x in r["groups"]] == list(range(start, start + 20))
        )
        bad = []
        nr = fp = total = extra = 0
        for x in r["groups"]:
            j = x["idx"]
            h = 256 if j % 4 else 0
            d = x["draft"]
            v = x["retry"]
            verify(d, 4, h)
            require(d["ids"] == ids["native", j])
            if h and k != "native":
                require(d["gap"] == gaps.setdefault(j, d["gap"]))
            else:
                require(d["gap"] is None)
            selected = bool(
                h
                and k in ("gate", "oracle")
                and d["gap"] <= 1 / 64
                and (k == "gate" or j in positives)
            )
            require(selected == bool(v))
            if v:
                verify(v, 4, 0)
                require(v["ids"] == ids["cold", j])
                nr += 1
                fp += int(j not in positives)
                extra += v["ms"]
            require(x["final"] == (v or d)["ids"])
            total += x["ms"]
            if x["final"] != ids["cold", j]:
                bad.extend(errors(load("qa")["rows"][j], x["final"], ids["cold", j]))
        c = r["clients"]
        require(len(c) == 80 and all(0 <= a < b for a, b in c))
        out.setdefault(k, []).append(
            {
                "p95": sorted(b - a for a, b in c)[75],
                "span": max(b for a, b in c),
                "service": total,
                "retry_ms": extra,
                "triggers": nr,
                "false": fp,
                "errors": bad,
            }
        )
    require(
        set(out) == {"native", "monitor", "gate", "oracle"}
        and all(len(v) == 4 for v in out.values())
    )
    res = {
        k: {
            **{
                m: round(mean(x[m] for x in v), 3)
                for m in ("p95", "span", "service", "retry_ms")
            },
            "triggers": sum(x["triggers"] for x in v) // 2,
            "false": sum(x["false"] for x in v) // 2,
            "errors": sorted({q for x in v for q in x["errors"]}),
            "runs": [round(x["p95"], 3) for x in v],
        }
        for k, v in out.items()
    }
    require(res["gate"]["errors"] == res["oracle"]["errors"])
    return {
        "arms": res,
        "vs_gate": effect(res["oracle"]["p95"], res["gate"]["p95"]),
        "vs_native": effect(res["oracle"]["p95"], res["native"]["p95"]),
    }


def transfer(train, name, meta):
    rows, ts = records(name, meta)
    out = {}
    for use_shape in (False, True):
        for threshold in (False, True):
            tp = fp = fn = tn = 0
            for j, x in enumerate(rows):
                if not j % 4:
                    continue
                fit = train["lengths"][str(ts[j]["l"])] if use_shape else train
                gap = x["late"]["draft"]["gap"]
                # Positive gap support is recovered from jumps of the FN curve.
                support = {
                    b[0] for a, b in zip(fit["curve"], fit["curve"][1:]) if b[2] < a[2]
                }
                selected = gap <= fit["limit"] if threshold else gap in support
                bad = x["native"]["final"] != x["cold"]["final"]
                tp += int(selected and bad)
                fp += int(selected and not bad)
                fn += int(not selected and bad)
                tn += int(not selected and not bad)
            out[
                ("shape_" if use_shape else "")
                + ("threshold" if threshold else "support")
            ] = {"tp": tp, "fp": fp, "fn": fn, "tn": tn}
    return out


def summary():
    sets = {
        "small": "engine-small",
        "wide": "engine-wide",
        "new": "new",
        "test-small": "test-small",
        "test-wide": "test-wide",
        "hold14": "hold14",
    }
    meta = ["small", "wide", "wide", "fresh-small", "fresh-wide", "fresh-wide"]
    result = {
        "frontier": {
            key: trade(n, m) for (key, n), m in zip(sets.items(), meta, strict=True)
        },
        "http": replay(json.loads((D / "oracle.json").read_text())),
    }

    result["transfer"] = {
        m: transfer(result["frontier"][m], n, f)
        for m, n, f in zip(
            ("small", "wide", "new"), list(sets.values())[3:], meta[3:], strict=True
        )
    }
    return result


if __name__ == "__main__":
    (D / "summary.json").write_bytes((json.dumps(summary(), indent=2) + "\n").encode())
