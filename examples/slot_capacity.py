"""Exact unbounded covering of response classes under a measured height grid."""

from collections import Counter
from fractions import Fraction
from functools import lru_cache


def measure(fingerprint, positions):
    targets = Counter(positions)
    classes = sorted(targets)
    return {
        "demand": [targets[c] for c in classes],
        "supply": [
            [m, *[counts[c] for c in classes]]
            for m in range(16, 2049, 16)
            for counts in [Counter(fingerprint(m))]
        ],
    }


def solve(record):
    # A minimum cost cover exists at or below the full height. Cap each residual at zero.
    demand = tuple(record["demand"])
    options = record["supply"]
    assert all(m > 0 and len(v) == len(demand) for m, *v in options)
    upper = options[-1][0]
    assert all(a >= b for a, b in zip(options[-1][1:], demand, strict=True))
    assert sum(demand) > 0 and min(demand) > 0
    assert all(min(v) >= 0 and sum(v) <= m for m, *v in options)
    costs = {}
    for m, *v in options:
        v = tuple(min(count, need) for count, need in zip(v, demand, strict=True))
        if any(v):
            costs[v] = min(costs.get(v, upper), m)

    @lru_cache(None)
    def dp(need):
        if not any(need):
            return 0, ()
        best = (upper + 1, ())
        k = next(i for i, q in enumerate(need) if q)
        for vector, m in costs.items():
            if not vector[k] or m >= best[0]:
                continue
            after = tuple(max(0, a - b) for a, b in zip(need, vector, strict=True))
            if m + sum(after) >= best[0]:
                continue
            cost, seq = dp(after)
            if m + cost < best[0]:
                best = (m + cost, (m, *seq))
        return best

    cost, path = dp(demand)
    rates = [max(Fraction(r[j + 1], r[0]) for r in options) for j in range(len(demand))]
    bounds = [n / rate for n, rate in zip(demand, rates, strict=True)]
    idx = bounds.index(max(bounds))
    return {
        "bottleneck": idx,
        "rate": str(rates[idx]),
        "bound": str(bounds[idx]),
        "minimum": cost,
        "calls": list(path),
        "single": min(
            m
            for m, *v in options
            if all(a >= b for a, b in zip(v, demand, strict=True))
        ),
    }
