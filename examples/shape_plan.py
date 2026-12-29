"""Retry planners. Positions are scheduler lanes, not vocabulary indices."""

import math


def plan(lengths, selected, mode):
    n = len(lengths)
    if not n or any(type(x) is not int or x < 1 for x in lengths):
        raise ValueError("invalid lengths")
    if (
        not selected
        or list(selected) != sorted(set(selected))
        or any(type(x) is not int or x < 0 or x >= n for x in selected)
    ):
        raise ValueError("invalid subset")
    if mode == "full":
        return list(lengths)
    if mode == "subset":
        return [x if i in selected else 0 for i, x in enumerate(lengths)]
    if mode not in ("slot", "aligned", "bucket"):
        raise ValueError(mode)
    # Fill every unselected lane with one private, disposable prompt.
    work = [x if i in selected else 1 for i, x in enumerate(lengths)]
    if mode != "slot":
        # Match each target's packed offset modulo 128 plus the trailing residue.
        for i, x in enumerate(lengths):
            if i not in selected:
                work[i] = 1 + (x - 1) % 128
    if mode == "bucket":
        # Keep at least the smaller of 4096 and the original prefill size.
        # Increase in multiples of 128 without exceeding the source lane length.
        deficit = min(sum(lengths), 4096) - sum(work)
        for i, x in enumerate(lengths):
            if deficit <= 0:
                break
            add = min(x - work[i], 128 * math.ceil(deficit / 128))
            work[i] += add
            deficit -= add
    return work


def build(prompts, selected, mode):
    work = plan(list(map(len, prompts)), selected, mode)
    ids = [
        p if mode == "full" or i in selected else [17] * work[i]
        for i, p in enumerate(prompts)
        if work[i]
    ]
    return ids, list(range(len(selected))) if mode == "subset" else list(selected)
