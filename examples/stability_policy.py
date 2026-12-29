"""Non-streaming stability gate. Only calibration may inspect paired cold answers."""
import math
from dataclasses import dataclass
from statistics import mean

# Qwen2.5-0.5B: 24 layers, 2 KV heads, 64 channels, K/V, FP16.
BYTES_PER_TOKEN = 24 * 2 * 64 * 2 * 2
GRID = (1/64, 1/32, 1/16, 1/8, 1/4, 1/2, 1.0)


def margin(top):
    """Top-2 log-probability difference, not a bound on cold-path error."""
    if not isinstance(top, dict) or len(top) < 2:
        raise ValueError("missing alternatives")
    values = sorted(top.values(), reverse=True)
    if not all(math.isfinite(x) for x in values):
        raise ValueError("nonfinite candidate score")
    return values[0] - values[1]


@dataclass(frozen=True)
class Policy:
    threshold: float
    max_bytes: int
    # Per traffic class: projected net milliseconds saved per admitted prefix byte.
    utility: dict

    def __post_init__(self):
        if not math.isfinite(self.threshold) or self.threshold < 0:
            raise ValueError("invalid margin")
        if type(self.max_bytes) is not int or self.max_bytes < 0:
            raise ValueError("invalid byte budget")
        if not all(math.isfinite(x) for x in self.utility.values()):
            raise ValueError("invalid utility")

    def admit(self, group, prefix):
        return (type(prefix) is int and prefix > 0 and prefix % 64 == 0
                and prefix * BYTES_PER_TOKEN <= self.max_bytes
                and self.utility.get(group, 0) > 0)

    def retry(self, warm):
        gaps = warm.get("gaps") or []
        return (not gaps or len(gaps) != len(warm["ids"])
                or any(not math.isfinite(g) or g <= self.threshold for g in gaps))


def fit(rows, max_bytes=20*2**20):
    if not rows or any(r["split"] != "cal" for r in rows):
        raise ValueError("calibration rows only")
    misses = [min(r["probe"]["gaps"]) for r in rows if r["cold"]["ids"] != r["probe"]["ids"]]
    limit = max(misses, default=0)
    tau = next((t for t in GRID if t >= limit), limit)
    policy = Policy(tau, max_bytes, {})
    utility = {}
    for group in sorted({r["group"] for r in rows}):
        pool = [r for r in rows if r["group"] == group]
        gains = []
        for row in pool:
            # Estimate the expected retry charge from the measured calibration cost.
            cold, probe = row["cold"], row["probe"]
            cost = probe["ms"] + (cold["ms"] if policy.retry(probe) else 0)
            gains.append((cold["ms"] - cost) / (row["prefix"] * BYTES_PER_TOKEN))
        utility[group] = mean(gains)
    return Policy(tau, max_bytes, utility)


def guarded(policy, group, prefix, warm, cold):
    """Callbacks issue the requests. No token may be released before this returns."""
    def fresh():
        result = cold()
        if result.get("hits") != 0 or not result.get("ids"):
            raise ValueError("fallback requires a fresh, nonempty response")
        return result

    if not policy.admit(group, prefix):
        return "bypass", fresh()
    draft = warm()
    if draft.get("hits") != prefix or policy.retry(draft):
        return "retry", fresh()
    return "accept", draft
