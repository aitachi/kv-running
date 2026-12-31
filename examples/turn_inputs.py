"""Freeze 14 groups with four distinct requests per prefix, disjoint from slot targets."""

import gzip
import hashlib
import json
import random
import sys
from pathlib import Path

from slot_inputs import prior_pool


def create(root, followup=False):
    tok, pool, _ = prior_pool(root)
    old = json.loads(Path("results/slots/inputs.json").read_text())
    assert [f"math-{j}" for j, _ in pool[:104]] == [
        k for r in old["rows"] for k in r["keys"]
    ]
    pool = pool[540:]
    rng = random.Random(21094)
    rng.shuffle(pool)
    if followup:
        pool = pool[800:]
    bg = [v for _, ids in pool[350:800] for v in ids]
    assert len(bg) > 16000
    rows = []
    off = 0
    grid = [
        512,
        2048,
        2048,
        512,
        2048,
        2048,
        512,
        2048,
        2048,
        512,
        4096,
        8192,
        4096,
        8192,
    ]
    for group, l in enumerate(grid):
        b = min(4, 8192 // l)
        s = 320 if l == 2048 else 256
        h = l - s
        for turn in range(4):
            targets = pool[off : off + b]
            ps = []
            for lane, (idx, q) in enumerate(targets):
                start = group * 311 + lane * 83
                header = tok.encode(f"\nExercise {idx}\n", add_special_tokens=False).ids
                assert len(header) + len(q) <= s
                ps.append(
                    bg[start : start + h]
                    + header
                    + bg[12000 : 12000 + s - len(q) - len(header)]
                    + q
                )
            off += b
            rows.append(
                {
                    "group": group,
                    "turn": turn,
                    "keys": [f"math-{j}" for j, _ in targets],
                    "l": l,
                    "s": s,
                    "ps": ps,
                }
            )
        for lane in range(b):
            seq = [r["ps"][lane] for r in rows[-4:]]
            assert len({tuple(p[:h]) for p in seq}) == 1
            assert len({tuple(p[h : h + 64]) for p in seq}) == 4
    raw = json.dumps(rows).encode()
    stem = "probe" if followup else "turn"
    Path(f"build/{stem}-input.gz").write_bytes(gzip.compress(raw, mtime=0))
    manifest = {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "rows": [{k: v for k, v in r.items() if k != "ps"} for r in rows],
    }
    Path(f"results/{stem}s/inputs.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    print(off, manifest["sha256"])


if __name__ == "__main__":
    create(sys.argv[1], sys.argv[2:] == ["probe"])
