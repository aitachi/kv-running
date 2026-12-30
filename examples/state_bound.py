"""Outward upper bounds for adverse drift of a greedy winner.

A numerical witness or a calibrated radius must be supplied separately.
Finite full-vocabulary logits, no masking, single shared history.
"""

import math
from fractions import Fraction

HALF = 65504
FP32_MAX = (2**24 - 1) * 2**104


def up(x):
    y = float(x)
    return math.nextafter(y, math.inf) if Fraction(y) < x else y


def budget(d, cap, hidden=None, *, reduction=False, identical_head=False):
    """Bound max_j(delta_j - delta_a), delta=cold-hot.

    hidden is an independently justified infinity radius, never an estimate
    from token agreement. Default: arbitrary finite half hidden inputs.
    reduction requires exact half products, at most 2d FP32 roundings,
    one optional finite output cast to half and no other operations.
    """
    if (
        type(d) is not int
        or not 1 <= d <= 8192
        or not math.isfinite(cap)
        or not 0 < cap <= HALF
    ):
        raise ValueError("invalid weight contract")
    if hidden is None:
        hidden = 2 * HALF
    if not math.isfinite(hidden) or not 0 <= hidden <= 2 * HALF:
        raise ValueError("invalid hidden-state radius")
    if identical_head and hidden == 0:
        return 0.0
    finite = 4 * FP32_MAX
    if not reduction:
        return up(Fraction(finite))
    q = Fraction(2 * d, 2**24 - 2 * d)
    w = d * Fraction(cap)
    residual = (q + (1 + q) * Fraction(1, 2048)) * w * HALF + Fraction(1, 2**25)
    return up(min(Fraction(finite), 2 * w * Fraction(hidden) + 4 * residual))


def rank_limit(xs, alpha):
    """Exchangeable marginal tolerance limit with a +infinity sentinel."""
    if not 0 < alpha < 1 or not xs or any(not math.isfinite(x) or x < 0 for x in xs):
        raise ValueError("invalid calibration")
    k = math.ceil((1 - Fraction(str(alpha))) * (len(xs) + 1))
    return sorted([*xs, math.inf])[k - 1]


def accept(gap, bound):
    if not math.isfinite(gap) or gap < 0 or math.isnan(bound) or bound < 0:
        raise ValueError("invalid interval")
    return gap > bound
