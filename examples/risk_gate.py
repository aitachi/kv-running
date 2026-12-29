"""Freeze two phase thresholds before test. No reference required at inference."""

CAP = 1 / 64


def train(samples):
    levels = [-1.0, -1.0]
    positives = 0
    for row in samples:
        for d, c, g in zip(row["draft"], row["cold"], row["gaps"]):
            if d == c:
                continue
            positives += 1
            j = next(i for i, (x, y) in enumerate(zip(d, c)) if x != y)
            phase = int(j >= len(d) // 2)
            levels[phase] = max(levels[phase], min(CAP, g[j]))
    return levels if positives else [0.0, 0.0]


def decide(gaps, levels):
    if not levels or any(len(g) < len(levels) or len(g) % len(levels) for g in gaps):
        raise ValueError("incompatible segments")
    return [
        i
        for i, g in enumerate(gaps)
        if any(
            tau >= 0
            and min(g[j * len(g) // len(levels) : (j + 1) * len(g) // len(levels)])
            <= tau
            for j, tau in enumerate(levels)
        )
    ]


def optimize(samples, parts=4):
    """Discrete cost minimization subject to preserving fixed-gate calibration recall."""
    import itertools

    if parts not in (1, 2, 4) or not samples:
        raise ValueError("invalid calibration")

    def score(t):
        misses = fp = calls = 0
        for r in samples:
            selected = set(decide(r["gaps"], t))
            calls += bool(selected)
            for i, (x, y) in enumerate(zip(r["cold"], r["draft"])):
                misses += int(x != y and i not in selected)
                fp += int(x == y and i in selected)
        return misses, fp, calls, sum(x >= 0 for x in t), sum(t), t

    return list(
        min(itertools.product((-1.0, 0.0, 1 / 128, CAP), repeat=parts), key=score)
    )


def expand(normal):
    """Calibration addendum for C only. Freeze cohort A fixed-arm drafts and cold references."""
    rows = list(normal["cal"])
    ref = {w["l"]: w["rows"] for w in normal["tests"] if w["arm"] == "cold"}
    for w in normal["tests"]:
        if w["arm"] == "fixed":
            for r, c in zip(w["rows"], ref[w["l"]]):
                rows.append(
                    {"draft": r["draft"], "cold": c["final"], "gaps": r["gaps"]}
                )
    if len(rows) != 36:
        raise ValueError("incomplete calibration")
    return rows
