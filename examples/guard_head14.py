"""Read only the cold and hot winner rows at archived first flips, CPU only."""

import hashlib
import json
import math
import struct
import sys
from pathlib import Path


def extract(root, trace):
    raw = trace.read_bytes()
    report = json.loads(raw)
    tensor = "lm_head.weight"
    index = (root / "model.safetensors.index.json").read_bytes()
    f = root / json.loads(index)["weight_map"][tensor]
    out = []
    with f.open("rb") as src:
        n = int.from_bytes(src.read(8), "little")
        header = json.loads(src.read(n))[tensor]
        rows, width = header["shape"]
        assert header["dtype"] in ("F16", "BF16")

        def vector(i):
            assert 0 <= i < rows
            src.seek(8 + n + header["data_offsets"][0] + 2 * width * i)
            data = src.read(2 * width)
            if header["dtype"] == "BF16":
                data = b"".join(
                    b"\0\0" + data[a : a + 2] for a in range(0, len(data), 2)
                )
                return struct.unpack(f"<{width}f", data)
            return struct.unpack(f"<{width}e", data)

        for r in report["rows"]:
            if "both" not in r:
                continue
            for i, (h, c, p) in enumerate(
                zip(r["both"]["ids"], r["cold"]["ids"], r["both"]["path"], strict=True)
            ):
                if h == c:
                    continue
                step = next(
                    j for j, (a, b) in enumerate(zip(h, c, strict=True)) if a != b
                )
                assert step + 1 == len(p)
                d = math.dist(vector(h[step]), vector(c[step]))
                radius = p[-1][2] / d
                out.append(
                    {
                        "idx": r["idx"],
                        "lane": i,
                        "step": step + 1,
                        "hot": h[step],
                        "cold": c[step],
                        "l2": p[-1][0],
                        "gap": p[-1][2],
                        "distance": d,
                        "radius_floor_if_linear": radius,
                    }
                )
    return {
        "trace_sha256": hashlib.sha256(raw).hexdigest(),
        "index_sha256": hashlib.sha256(index).hexdigest(),
        "tensor": header,
        "rows": out,
    }


if __name__ == "__main__":
    print(json.dumps(extract(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
