"""Freeze previously unused GSM8K target IDs for the AWQ layout experiment."""

import gzip
import hashlib
import json
import random
import sys
from pathlib import Path

from tokenizers import Tokenizer


def read_gzip(name):
    return json.loads(gzip.decompress(Path("build/" + name + ".gz").read_bytes()))


def prior_pool(root):
    tok = Tokenizer.from_file(str(Path(root) / "Qwen2.5-0.5B-Instruct/tokenizer.json"))
    excluded = {int(t[0]) for t in read_gzip("online-q05")["tails"]}
    excluded.update(
        int(k[5:])
        for n in ("dec", "state")
        for r in read_gzip(n + "-q05")
        for k in r["keys"]
        if k.startswith("math-")
    )
    prev = read_gzip("lt-q05")
    second = Tokenizer.from_file(
        str(Path(root) / "SmolLM2-135M-Instruct/tokenizer.json")
    )
    original = []
    for i, s in enumerate(
        Path("build/train.jsonl").read_text(encoding="utf8").splitlines()
    ):
        if i in excluded:
            continue
        q = "Question: " + json.loads(s)["question"] + "\nAnswer:"
        if (
            max(len(t.encode(q, add_special_tokens=False).ids) for t in (tok, second))
            <= 240
        ):
            original.append(i)
    random.Random(730219).shuffle(original)
    assert original[:716] == [i for r in prev for i in r["keys"]]
    excluded.update(original[:810])
    pool = []
    for i, s in enumerate(
        Path("build/train.jsonl").read_text(encoding="utf8").splitlines()
    ):
        if i in excluded:
            continue
        ids = tok.encode(
            "Question: " + json.loads(s)["question"] + "\nAnswer:",
            add_special_tokens=False,
        ).ids
        if 16 <= len(ids) <= 240:
            pool.append((i, ids))
    rng = random.Random(312614)
    rng.shuffle(pool)
    return tok, pool, rng


def create(root):
    _, pool, rng = prior_pool(root)
    bg = [j for _, ids in pool[320:540] for j in ids]
    assert len(bg) > 8192
    grid = (
        [(4, 512, 256)] * 12
        + [(4, 2048, 320)] * 9
        + [(2, 4096, 256)] * 6
        + [(1, 8192, 256)] * 8
    )
    rng.shuffle(grid)
    rows = []
    off = 0
    for b, l, s in grid:
        group = pool[off : off + b]
        off += b
        rows.append(
            {
                "keys": [f"math-{i}" for i, _ in group],
                "domain": "math",
                "l": l,
                "s": s,
                "ps": [bg[: l - len(q)] + q for _, q in group],
            }
        )
    raw = json.dumps(rows).encode()
    Path("build/slot-input.gz").write_bytes(gzip.compress(raw, mtime=0))
    print(off, hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    create(sys.argv[1])
