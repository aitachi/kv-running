"""Disjoint exact questions and fixed random batch split."""

import gzip
import hashlib
import json
import random
import sys
from pathlib import Path

from tokenizers import Tokenizer


def main(root):
    seed = 370122
    train = Path("build/train.jsonl")
    sig = hashlib.sha256(train.read_bytes()).hexdigest()
    assert sig == "17f347dc51477c50d4efb83959dbb7c56297aba886e5544ee2aaed3024813465"

    def questions(p):
        return [
            json.loads(s)["question"]
            for s in Path(p).read_text(encoding="utf8").splitlines()
        ]

    qs = questions(train)
    seen = set(questions("build/stability/gsm.jsonl"))
    idx = list(range(len(qs)))
    rng = random.Random(seed)
    rng.shuffle(idx)
    grid = (
        [(4, 512, 256)] * 60
        + [(4, 1024, 256)] * 24
        + [(4, 2048, 320)] * 24
        + [(2, 4096, 256)] * 12
    )
    rng.shuffle(grid)
    tokens = {
        k: Tokenizer.from_file(str(Path(root) / n / "tokenizer.json"))
        for k, n in [
            ("q05", "Qwen2.5-0.5B-Instruct"),
            ("smol", "SmolLM2-135M-Instruct"),
        ]
    }
    pairs = {k: [] for k in tokens}
    for i in idx:
        if qs[i] in seen:
            continue
        ids = {
            k: t.encode(
                "\nQuestion: " + qs[i] + "\nAnswer:", add_special_tokens=False
            ).ids
            for k, t in tokens.items()
        }
        if max(map(len, ids.values())) > 248:
            continue
        seen.add(qs[i])
        for k in tokens:
            pairs[k].append([i, ids[k]])
        if len(pairs["q05"]) == sum(b for b, l, s in grid):
            break
    for k, rows in pairs.items():
        # Disjoint demonstration source, independent of calibration and evaluation.
        other = [qs[i] for i in idx if qs[i] not in seen][:96]
        context = (
            tokens[k]
            .encode(
                "Solve the following problems.\n" + "\n".join(other),
                add_special_tokens=False,
            )
            .ids[:4096]
        )
        assert len(context) == 4096
        raw = json.dumps(
            {"base": context, "tails": rows, "grid": grid, "seed": seed, "sha": sig}
        ).encode()
        Path("build/online-" + k + ".gz").write_bytes(gzip.compress(raw, mtime=0))
        print(k, len(rows), sum(b for b, l, s in grid[:49]))


if __name__ == "__main__":
    main(sys.argv[1])
