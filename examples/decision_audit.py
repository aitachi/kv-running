"""Audit the local decision experiment without model weights."""

import json
import math
import random
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "results" / "decision"


def check(cond):
    if not cond:
        raise ValueError("incomplete or inconsistent trace")


def read(k):
    return json.loads((D / (k + ".json")).read_text(encoding="utf8"))


def ci(rows, k):
    def pct(rs):
        return 100 * (sum(x[k]["ms"] for x in rs) / sum(x["hot"]["ms"] for x in rs) - 1)

    gen = random.Random(640)
    vals = sorted(pct(gen.choices(rows, k=len(rows))) for _ in range(2000))
    return [round(x, 2) for x in [pct(rows), vals[49], vals[1949]]]


def bad(row, k, ref="cold"):
    return [
        key for key, a, b in zip(row["keys"], row[k]["ids"], row[ref]["ids"]) if a != b
    ]


def verify_event(e, v, t):
    j, i, a, b, level, val, limit, new = e
    check(
        a != b
        and v["ids"][i][j] == new
        and v["gaps"][i][j] <= t
        and not v["multi"][i][j]
    )
    check(
        level in (0, 32, 64)
        and math.isfinite(val)
        and (level == 0 or abs(val) > limit >= 0)
    )
    check(new == (a if val > 0 else b if val < 0 else min(a, b)))


def interval_screen(rows, tau):
    """Retrospective only. Reuse events up to the first intervention.
    When that leaves missing evidence, conservatively retain the batch alarm.
    """
    ans = []
    for radius in [1 / 256, 1 / 128, 1 / 64, 2 / 64, 3 / 64]:
        flags = []
        for r in rows:
            v = r["local"]
            alarm = False
            for i, (gs, multi) in enumerate(zip(v["gaps"], v["multi"])):
                for j, g in enumerate(gs):
                    if g > tau:
                        continue
                    if multi[j]:
                        alarm = True
                        break
                    e = next(e for e in v["events"] if e[:2] == [j, i])
                    if e[2] != e[-1] or e[5] - e[6] <= radius:
                        alarm = True
                        break
                if alarm:
                    break
            flags.append(alarm)
        ans.append(
            {
                "radius": radius,
                "flags": sum(flags),
                "false": sum(
                    flag and not bad(r, "hot") for flag, r in zip(flags, rows)
                ),
                "missed": sum(
                    len(bad(r, "hot")) for flag, r in zip(flags, rows) if not flag
                ),
            }
        )
    return ans


def trace(rows, tau):
    """Count only events up to and including first departure from hot per lane."""
    frontier = []
    for t in sorted({0.0, 1 / 64, 2 / 64, tau}):
        if t > tau:
            continue
        flags = [min(map(min, r["watch"]["gaps"])) <= t for r in rows]
        frontier.append(
            {
                "t": t,
                "flags": sum(flags),
                "false": sum(
                    not bad(r, "hot") and flag for flag, r in zip(flags, rows)
                ),
                "missed": sum(
                    len(bad(r, "hot")) for flag, r in zip(flags, rows) if not flag
                ),
            }
        )
    changes = []
    failures = []
    for r in rows:
        v = r["local"]
        by_step = {(i, j): e for e in v["events"] for j, i in [e[:2]]}
        for i, (key, h, c, l) in enumerate(
            zip(r["keys"], r["hot"]["ids"], r["cold"]["ids"], v["ids"])
        ):

            def firstdiff(a, b):
                return next((j for j, (x, y) in enumerate(zip(a, b)) if x != y), 32)

            a = firstdiff(h, c)
            b = firstdiff(h, l)
            if b < 32:
                e = by_step[i, b]
                check(e[2] == h[b] and e[-1] == l[b])
                changes.append(
                    {
                        "key": key,
                        "step": b + 1,
                        "first_error": a + 1 if a < 32 else None,
                        "same_history": b <= a,
                        "correct_here": b == a and l[b] == c[b],
                        "fixed": l == c,
                        "added": a == 32,
                        "event": e,
                    }
                )
            if a < 32:
                why = (
                    "earlier change"
                    if b < a
                    else "above threshold"
                    if v["gaps"][i][a] > tau
                    else "ambiguous"
                    if v["multi"][i][a]
                    else "kept hot"
                    if b > a
                    else "right rival"
                    if c[a] == l[a]
                    else "wrong rival"
                )
                failures.append(
                    {
                        "key": key,
                        "step": a + 1,
                        "cold": c[a],
                        "hot": h[a],
                        "reason": why,
                        "event": by_step.get((i, a)) if b >= a else None,
                    }
                )
    return {
        "interval": interval_screen(rows, tau),
        "frontier": frontier,
        "changes": changes,
        "failures": failures,
    }


def one(m):
    a, b = read(m + "-std"), read(m + "-bi")
    check(all(a[k] == b[k] for k in ("version", "model", "gpu", "tau")))
    tau = a["tau"]
    check(tau == (3 / 64 if m == "7b" else 1 / 64))
    rows = a["rows"]
    check(len(rows) == len(b["rows"]) == 30)
    check(len({k for x in rows for k in x["keys"]}) == 96)
    for x, y in zip(rows, b["rows"]):
        check(all(x[k] == y[k] for k in ("domain", "keys", "l", "s")))
        check(
            set(x["order"])
            == {"hot", "cold", "watch", "early", "late", "local", "combined"}
        )
        for r in (x, y):
            for k in r["order"]:
                v = r[k]
                check(
                    len(v["ids"]) == len(x["keys"])
                    and all(len(ids) == 32 for ids in v["ids"])
                )
                check(
                    v["ms"] > 0
                    and v["peak"] > 0
                    and v["hit"] == (0 if k == "cold" else x["l"] - x["s"])
                )
        for k in ("local", "combined"):
            v = x[k]
            expected = {
                (j, i)
                for i, g in enumerate(v["gaps"])
                for j, h in enumerate(g)
                if h <= tau and not v["multi"][i][j]
            }
            check(
                expected == {(e[0], e[1]) for e in v["events"]}
                and len(expected) == len(v["events"])
            )
            for e in v["events"]:
                verify_event(e, v, tau)
        w = x["watch"]
        check(w["ids"] == x["hot"]["ids"])
        retry = w.get("retry")
        check(bool(retry) == (min(map(min, w["gaps"])) <= tau))
        if retry:
            check(retry["hit"] == 0 and len(retry["ids"]) == len(x["keys"]))
        x["guard"] = {
            **(retry or w),
            "ms": w["ms"] + (retry or {}).get("ms", 0),
            "peak": max(w["peak"], (retry or {}).get("peak", 0)),
            "prime": w["prime"],
        }
        x["bi"] = y["hot"]
        x["bicold"] = y["cold"]
    stats = {
        "setup": a["setup"],
        "bi_within": sum(len(bad(x, "bi", "bicold")) for x in rows),
        "tau": tau,
    }
    for k in (
        "cold",
        "hot",
        "watch",
        "guard",
        "local",
        "early",
        "late",
        "combined",
        "bi",
    ):
        errors = [i for x in rows for i in bad(x, k)]
        base = [i for x in rows for i in bad(x, "hot")]
        z = {
            "errors": errors,
            "n": len(errors),
            "fixed": sorted(set(base) - set(errors)),
            "added": sorted(set(errors) - set(base)),
            "ts": round(sum(x[k]["ms"] for x in rows), 2),
            "peak": round(max(x[k]["peak"] for x in rows), 2),
            "prime": round(sum(x[k]["prime"] for x in rows), 2),
            "delta": ci(rows, k),
            "touched": sum(x[k]["patched"] > 0 for x in rows),
            "domain": {
                name: sum(len(bad(x, k)) for x in rows if x["domain"] == name)
                for name in ("math", "reading", "python")
            },
            "length": {
                str(l): sum(len(bad(x, k)) for x in rows if x["l"] == l)
                for l in sorted({x["l"] for x in rows})
            },
        }
        if k in ("guard", "local", "combined"):
            acts = [
                bool(x["watch"].get("retry"))
                if k == "guard"
                else any(e[2] != e[-1] for e in x[k]["events"])
                for x in rows
            ]
            ref = "late" if k == "combined" else "hot"
            z.update(
                actions=sum(acts),
                false=sum(v and not bad(x, ref) for v, x in zip(acts, rows)),
                miss=sum(not v and bool(bad(x, ref)) for v, x in zip(acts, rows)),
            )
        if k in ("local", "combined"):
            ev = [e for x in rows for e in x[k]["events"]]
            z.update(
                calls=len(ev),
                swaps=sum(e[2] != e[-1] for e in ev),
                levels={str(i): sum(e[4] == i for e in ev) for i in [32, 64, 0]},
                multi=sum(
                    g <= tau and multi
                    for x in rows
                    for gs, ms in zip(x[k]["gaps"], x[k]["multi"])
                    for g, multi in zip(gs, ms)
                ),
            )
        if k == "guard":
            z["extra_prefill"] = sum(
                x["l"] * len(x["keys"]) for x in rows if x["watch"].get("retry")
            )
        stats[k] = z
    stats["trace"] = trace(rows, tau)
    return stats


def legacy(m):
    old = json.loads(
        (D.parent / "online" / f"{m}-std.json").read_text(encoding="utf8")
    )["batches"][49:]
    x = read(m + "-legacy")
    rows = x["rows"]
    check(len(rows) == len(old) == 71 and x["mode"] == "legacy")
    actions = false = old_actions = old_false = drift = mis = stale = 0
    scans = false_scans = missed_scans = 0
    base = []
    after = []
    events = []
    for r, o in zip(rows, old):
        check(
            r["keys"] == o["keys"]
            and r["s"] == o["s"]
            and r["l"] == o["l"]
            and o["budget"] == x["tau"]
        )
        r["cold"] = o["cold"]
        r["watch"] = o["watch"]
        drift += len(bad({**r, "arch": o["hot"]}, "hot", "arch"))
        v = r["local"]
        for e in v["events"]:
            verify_event(e, v, x["tau"])
        events.extend(v["events"])
        scan = bool(v["events"])
        scans += scan
        false_scans += int(scan and not bad(r, "hot"))
        missed_scans += int(not scan and bool(bad(r, "hot")))
        act = any(e[2] != e[-1] for e in v["events"])
        actions += act
        false += int(act and not bad(r, "hot"))
        mis += int(not act and bool(bad(r, "hot")))
        base.extend(bad(r, "hot"))
        after.extend(bad(r, "local"))
        old_actions += int(bool(o["watch"].get("retry")))
        old_false += int(bool(o["watch"].get("retry")) and not bad(o, "hot"))
        stale += len(
            bad({**o, "guard": o["watch"].get("retry") or o["watch"]}, "guard")
        )
    return {
        "trace": trace(rows, x["tau"]),
        "scans": scans,
        "false_scans": false_scans,
        "missed_scans": missed_scans,
        "old_actions": old_actions,
        "old_false": old_false,
        "old_final": stale,
        "base": base,
        "local": after,
        "actions": actions,
        "false": false,
        "miss": mis,
        "drift": drift,
        "calls": len(events),
        "levels": {str(j): sum(e[4] == j for e in events) for j in (32, 64, 0)},
        "fixed": sorted(set(base) - set(after)),
        "added": sorted(set(after) - set(base)),
        "delta": ci(rows, "local"),
        "times": {k: round(sum(r[k]["ms"] for r in rows), 2) for k in ("hot", "local")},
        "peak": {
            k: round(max(r[k]["peak"] for r in rows), 2) for k in ("hot", "local")
        },
    }


def reactive(m):
    a, b = read(m + "-std"), read(m + "-react")
    check(all(a[k] == b[k] for k in ("gpu", "version", "model", "tau")))
    rows = b["rows"]
    check(len(rows) == 30 and b["mode"] == "react")
    replay = false = accepted = drift = miss = extra = applied = 0
    for x, r in zip(a["rows"], rows):
        check(all(x[k] == r[k] for k in ("keys", "l", "s", "domain")))
        r["cold"] = x["cold"]
        drift += len(bad({**r, "arch": x["hot"]}, "hot", "arch"))
        v = r["local"]
        check(v["hit"] == r["hot"]["hit"] == r["l"] - r["s"])
        swaps = [e for e in v["events"] if e[2] != e[-1]]
        step = swaps[0][0] if swaps else 31
        expected = {
            (j, i)
            for i, g in enumerate(v["gaps"])
            for j, h in enumerate(g)
            if j <= step and h <= b["tau"] and not v["multi"][i][j]
        }
        check(
            expected == {(e[0], e[1]) for e in v["events"]}
            and len(expected) == len(v["events"])
        )
        for e in v["events"]:
            j, i, a0, alt, lev, val, limit, new = e
            check(a0 == r["hot"]["ids"][i][j] and a0 != alt)
            check(
                lev in [0, 32, 64]
                and math.isfinite(val)
                and (not lev or abs(val) > limit >= 0)
            )
            check(new == (a0 if val > 0 else alt if val < 0 else min(a0, alt)))
        check(bool(swaps) == ("replay" in v))
        replay += bool(swaps)
        false += int(bool(swaps) and not bad(r, "hot"))
        miss += int(not swaps and bool(bad(r, "hot")))
        ids = list(r["hot"]["ids"])
        if swaps:
            w = v["replay"]
            check(w["hit"] == r["l"] - 64 and w["ms"] > 0)
            applied += int(w["patched"] > 0)
            extra += 64 * len(ids)
            for j, i, _, _, _, _, _, new in swaps:
                proposal = w["ids"][i]
                if proposal[:j] == ids[i][:j] and proposal[j] == new:
                    ids[i] = proposal
                    accepted += 1
            v["ms"] += w["ms"]
            v["peak"] = max(v["peak"], w["peak"])
        check(ids == v["ids"] and all(len(y) == 32 for y in ids))
    base = [i for r in rows for i in bad(r, "hot")]
    after = [i for r in rows for i in bad(r, "local")]
    return {
        "setup": b["setup"],
        "calls": sum(len(r["local"]["events"]) for r in rows),
        "actions": replay,
        "false": false,
        "miss": miss,
        "padded": applied,
        "accepted": accepted,
        "drift": drift,
        "extra_prefill": extra,
        "base": base,
        "errors": after,
        "n": len(after),
        "fixed": sorted(set(base) - set(after)),
        "added": sorted(set(after) - set(base)),
        "delta": ci(rows, "local"),
        "times": {k: round(sum(r[k]["ms"] for r in rows), 2) for k in ("hot", "local")},
        "peak": {
            k: round(max(r[k]["peak"] for r in rows), 2) for k in ("hot", "local")
        },
    }


def analyze():
    keys = [
        [x["keys"] for x in read(m + "-std")["rows"]] for m in ("7b", "q05", "smol")
    ]
    check(keys[0] == keys[1] == keys[2])
    return {
        m: {**one(m), "legacy": legacy(m), "react": reactive(m)}
        for m in ("7b", "q05", "smol")
    }


if __name__ == "__main__":
    (D / "summary.json").write_text(
        json.dumps(analyze(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
