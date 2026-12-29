"""Windowed joint replay. Keys are (source batch, lane) in arrival order."""

from collections import defaultdict


def jobs(keys, mode, width=8):
    if (
        not keys
        or len(set(keys)) != len(keys)
        or width < 1
        or any(i < 0 or j < 0 or j >= width for i, j in keys)
    ):
        raise ValueError("invalid ticket")
    if mode in ("full", "subset"):
        groups = defaultdict(dict)
        for i, j in keys:
            groups[i][j] = (i, j)
        for lanes in groups.values():
            yield (
                [lanes.get(j) for j in range(width)]
                if mode == "full"
                else list(lanes.values())
            )
        return
    if mode == "lane":
        queue = []
        for pair in keys:
            j = pair[1]
            dst = next((slots for slots in queue if slots[j] is None), None)
            if dst is None:
                dst = [None] * width
                queue.append(dst)
            dst[j] = pair
        yield from queue
        return
    if mode not in ("pack", "half", "tight"):
        raise ValueError(mode)
    n = max(1, width // 2) if mode == "half" else width
    for begin in range(0, len(keys), n):
        part = keys[begin : begin + n]
        yield part if mode == "tight" else part + [None] * (n - len(part))


def windows(batches, size):
    if size < 1:
        raise ValueError("invalid window")
    for i in range(0, len(batches), size):
        keys = [
            (k, j)
            for k in range(i, min(i + size, len(batches)))
            for j in batches[k]["early"]["retries"]
        ]
        if keys:
            yield i, keys


def dispatch(pending, clock, spacing, policy, width=8):
    """FIFO tickets in arrival order. Idle time ends at the first release."""
    if (
        not pending
        or spacing < 0
        or clock < 0
        or policy not in ("ready", "full", "subset")
    ):
        raise ValueError("invalid dispatch")
    clock = max(clock, pending[0][0] * spacing)
    selected = []
    for i, j in pending:
        if (
            len(selected) == width
            or i * spacing > clock
            or (policy != "ready" and i != pending[0][0])
        ):
            break
        selected.append((i, j))
    return clock, selected, len(selected) if policy == "subset" else width
