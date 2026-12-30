"""Check the actual precision ladder against exact dyadic inner products."""

import json
import sys
from collections import Counter
from pathlib import Path

import torch
from decision_math import verify


def main(dest):
    rows = []
    gen = torch.Generator().manual_seed(640)
    for width in [64, 576, 896, 3584, 8192]:
        counts = Counter()
        for i in range(128):
            h, a, b = torch.randn((3, width), generator=gen, dtype=torch.float16)
            if i % 4 == 1:
                b = a.clone()
            if i % 4 == 2:
                b = a.clone()
                b[0] = torch.nextafter(a[0], torch.tensor(float("inf"), dtype=h.dtype))
            if i % 4 == 3:
                h.fill_(65504)
                a.fill_(65504)
                b.copy_(a)
                h[-1] = 2**-24
                a[-1] = 2**-24
                b[-1] = 0
            x, y, z = torch.stack([h, a, b]).double().mul(2**24).long().tolist()
            exact = sum(v * (u - w) for v, u, w in zip(x, y, z))
            sign, level, val, limit = verify(h, a, b)
            assert sign == (exact > 0) - (exact < 0)
            if level:
                assert abs(exact / 2**48 - val) <= limit
            counts[level] += 1
        rows.append({"width": width, "levels": dict(counts)})
    Path(dest).write_text(
        json.dumps(
            {
                "seed": 640,
                "device": "cpu",
                "torch": str(torch.__version__),
                "rows": rows,
            },
            indent=2,
        )
        + "\n"
    )


if __name__ == "__main__":
    main(sys.argv[1])
