"""Target-disjoint random GSM8K batch groups for split calibration."""

import gzip
import json
import random
import sys
from pathlib import Path

from tokenizers import Tokenizer


def read(n):
    return json.loads(gzip.decompress(Path("build/" + n + ".gz").read_bytes()))


def create(root):
    rng = random.Random(730219)
    old = {int(t[0]) for t in read("online-q05")["tails"]}
    old.update(
        int(k[5:])
        for name in ["dec", "state"]
        for r in read(name + "-q05")
        for k in r["keys"]
        if k.startswith("math-")
    )
    enc = {
        k: Tokenizer.from_file(str(Path(root) / m / "tokenizer.json"))
        for k, m in [
            ("q05", "Qwen2.5-0.5B-Instruct"),
            ("smol", "SmolLM2-135M-Instruct"),
        ]
    }
    pool = []
    for i, s in enumerate(
        Path("build/train.jsonl").read_text(encoding="utf8").splitlines()
    ):
        if i in old:
            continue
        t = "Question: " + json.loads(s)["question"] + "\nAnswer:"
        tok = {k: v.encode(t, add_special_tokens=False).ids for k, v in enc.items()}
        if max(map(len, tok.values())) <= 240:
            pool.append((i, tok))
    rng.shuffle(pool)
    grid = [rng.choice([(512, 256), (2048, 320)]) for _ in range(179)]
    for k in enc:
        background = [t for _, tokens in pool[716:810] for t in tokens[k]]
        assert len(background) > 2048
        data = []
        for j, (l, s) in enumerate(grid):
            rows = pool[4 * j : 4 * j + 4]
            data.append(
                {
                    "keys": [i for i, _ in rows],
                    "l": l,
                    "s": s,
                    "ps": [background[: l - len(v[k])] + v[k] for _, v in rows],
                }
            )
        Path(f"build/lt-{k}.gz").write_bytes(
            gzip.compress(json.dumps(data).encode(), mtime=0)
        )


if __name__ == "__main__":
    create(sys.argv[1])
