"""Sign verifier for finite FP16 operands and 1 <= width <= 8192."""

import torch


def verify(h, a, b):
    assert (
        h.dtype == a.dtype == b.dtype == torch.float16
        and h.ndim == 1
        and h.shape == a.shape == b.shape
        and 1 <= len(h) <= 8192
    )
    # Binary16 x binary16 products fit binary32. Non-fused operations.
    for dtype, u, bits in (
        (torch.float32, 2.0**-24, 32),
        (torch.float64, 2.0**-53, 64),
    ):
        products = h.to(dtype) * torch.stack([a, b]).to(dtype)
        raw = products[0] - products[1]
        val, mass = torch.stack([raw.sum(), products.abs().sum()]).tolist()
        bound = 4 * len(h) * u * mass
        if abs(val) > bound:
            return (1 if val > 0 else -1), bits, val, bound
    x, y, z = torch.stack([h, a, b]).double().mul(2**24).long().tolist()
    exact = sum(v * (l - r) for v, l, r in zip(x, y, z))
    return (exact > 0) - (exact < 0), 0, exact / 2**48, 0.0
