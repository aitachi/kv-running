"""Matched risk-set analysis at the first divergence, with no post-event steps."""

from statistics import mean

from .guard_audit import records, require


def rank(x, controls):
    return mean((x > v) + 0.5 * (x == v) for v in controls)


def matched(name, meta):
    rows, inputs = records(name, meta)
    events = []
    for j, r in enumerate(rows):
        if j % 4 == 0:
            continue
        for i, (path, c, h) in enumerate(
            zip(r["both"]["path"], r["cold"]["ids"], r["both"]["ids"], strict=True)
        ):
            end = next(
                (k + 1 for k, (a, b) in enumerate(zip(c, h, strict=True)) if a != b), 32
            )
            require(len(path) == end)
            for step, (l2, linf, gap, loss, dz) in enumerate(path, 1):
                diff = c[step - 1] != h[step - 1]
                require(not diff or gap <= loss and gap <= 2 * dz)
                events.append((diff, j, i, step, inputs[j]["l"], gap, l2, linf, dz))
    output = {}
    for strict in (False, True):
        cases = []
        for hit, j, i, t, l, g, *features in events:
            if not hit:
                continue
            # One control observation per other sequence at the same step in strict mode.
            pool = [
                e
                for e in events
                if not e[0]
                and e[1] // 4 != j // 4
                and e[4] == l
                and e[5] == g
                and (not strict or e[3] == t)
            ]
            cases.append(
                {
                    "batch": j,
                    "row": i,
                    "step": t,
                    "length": l,
                    "gap": g,
                    "controls": len(pool),
                    "scores": [
                        rank(x, [e[a + 6] for e in pool])
                        for a, x in enumerate(features)
                    ]
                    if pool
                    else None,
                }
            )
        used = [c["scores"] for c in cases if c["scores"]]
        output["step" if strict else "pooled"] = {
            "cases": cases,
            "matched": len(used),
            "concordance": [round(mean(x), 4) for x in zip(*used, strict=True)],
        }
    pos = [
        c["scores"] for c in output["pooled"]["cases"] if c["gap"] > 0 and c["scores"]
    ]
    output["positive_only"] = {
        "matched": len(pos),
        "concordance": [round(mean(x), 4) for x in zip(*pos, strict=True)],
    }
    output["steps"] = len(events)
    output["flips"] = sum(e[0] for e in events)
    output["positive_margin"] = sum(e[0] and e[5] > 0 for e in events)
    return output


def audit():
    return {
        k: matched(k, m)
        for k, m in (("diag-small", "small"), ("diag-wide", "wide"), ("diag", "wide"))
    }
