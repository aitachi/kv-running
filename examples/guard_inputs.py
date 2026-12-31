"""Two disjoint replications with paired question IDs across tokenizers."""

import gzip
import hashlib
import json
import random
import sys
from pathlib import Path

from slot_inputs import Tokenizer, prior_pool


def make(root, blind=False, trial=False):
    tok, pool, _ = prior_pool(root)
    second = Tokenizer.from_file(
        str(Path(root) / "SmolLM2-135M-Instruct/tokenizer.json")
    )
    pool = pool[540:]
    random.Random(21094).shuffle(pool)
    qs = [
        json.loads(x)["question"]
        for x in Path("build/train.jsonl").read_text(encoding="utf8").splitlines()
    ]
    pool = pool[2400:] if blind else pool[1600:]
    if blind:
        random.Random(9058).shuffle(pool)
    if trial:
        skip = {
            k
            for name in ("wide", "fresh-wide")
            for row in json.loads(Path(f"results/guard/{name}.json").read_bytes())[
                "rows"
            ]
            for k in row["keys"]
        }
        pool = [x for x in pool if f"math-{x[0]}" not in skip]
        random.Random(349155).shuffle(pool)
    targets = [
        i
        for i, _ in pool
        if len(
            second.encode(
                "Question: " + qs[i] + "\nAnswer:", add_special_tokens=False
            ).ids
        )
        <= 240
    ][:368]
    assert len(targets) == 368
    grid = [
        t["l"]
        for t in json.loads(Path("results/probes/inputs.json").read_text())["rows"][::4]
    ] * 2
    for name, enc in [("wide", tok), ("small", second)]:

        def tokens(i, enc=enc):
            return enc.encode(
                "Question: " + qs[i] + "\nAnswer:", add_special_tokens=False
            ).ids

        bg = [x for i, _ in pool[-400:] if i not in targets for x in tokens(i)]
        assert len(bg) > 22000
        rows = []
        offset = 0
        for group, l in enumerate(grid):
            if l == 8192 and name == "small":
                l = 8128
            b = min(4, 8192 // l)
            s = 320 if l == 2048 else 256
            for turn in range(4):
                ps = []
                names = []
                for lane in range(b):
                    i = targets[offset]
                    offset += 1
                    q = tokens(i)
                    hd = enc.encode(f"\nExercise {i}\n", add_special_tokens=False).ids
                    start = group * 311 + lane * 83
                    p = (
                        bg[start : start + l - s]
                        + hd
                        + bg[20000 : 20000 + s - len(q) - len(hd)]
                        + q
                    )
                    assert len(p) == l
                    ps.append(p)
                    names.append(f"math-{i}")
                rows.append(
                    {
                        "ps": ps,
                        "keys": names,
                        "l": l,
                        "s": s,
                        "turn": turn,
                        "group": group,
                    }
                )
        if trial:
            rows = rows[:56]
            name = "trial-" + name
        elif blind:
            name = "fresh-" + name
        blob = json.dumps(rows).encode()
        Path(f"build/guard-{name}.gz").write_bytes(gzip.compress(blob, mtime=0))
        d = Path("results/dispatch" if trial else "results/guard")
        d.mkdir(exist_ok=True)
        (d / f"{name}.json").write_bytes(
            (
                json.dumps(
                    {
                        "sha256": hashlib.sha256(blob).hexdigest(),
                        "rows": [
                            {k: v for k, v in r.items() if k != "ps"} for r in rows
                        ],
                    },
                    indent=2,
                )
                + "\n"
            ).encode()
        )
        print(name, offset, len(blob))


if __name__ == "__main__":
    make(Path(sys.argv[1]), sys.argv[2:] == ["blind"], sys.argv[2:] == ["trial"])
