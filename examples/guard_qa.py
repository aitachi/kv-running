"""Build a separate repeated-document SQuAD service workload for study two."""

import gzip
import hashlib
import json
import random
import sys
from pathlib import Path

from tokenizers import Tokenizer


def build(root, fresh=False, next_set=False):
    tok = Tokenizer.from_file(str(root / "Qwen2.5-0.5B-Instruct/tokenizer.json"))

    def ids(s):
        return tok.encode(s, add_special_tokens=False).ids

    skip = {
        k
        for name in ("dec-q05", "state-q05")
        for row in json.loads(
            gzip.decompress(Path("build/" + name + ".gz").read_bytes())
        )
        for k in row["keys"]
    }
    data = json.loads(Path("build/stability/squad.json").read_text(encoding="utf8"))[
        "data"
    ]
    pool = []
    seen = set()
    for doc in data:
        for p in doc["paragraphs"]:
            c = ids(p["context"])
            q = [
                (x["id"], ids("\nQuestion: " + x["question"] + "\nAnswer:"))
                for x in p["qas"]
            ]
            if (
                len(q) < 4
                or len(c) > 256
                or len(c) < 96
                or any(i in skip or len(v) > 64 for i, v in q[:4])
                or p["context"] in seen
            ):
                continue
            if len({tuple(v) for i, v in q[:4]}) < 4:
                continue
            pool.append((c, q[:4]))
            seen.add(p["context"])
    random.Random(14433).shuffle(pool)
    if fresh:
        pool = (
            pool[200:240]
            if next_set == "serve22"
            else pool[160:200]
            if next_set == "audit"
            else pool[120:160]
            if next_set == "hold"
            else pool[80:120]
            if next_set
            else pool[40:80]
        )
    name = (
        "serve22"
        if next_set == "serve22"
        else "audit"
        if next_set == "audit"
        else "hold"
        if next_set == "hold"
        else "next"
        if next_set
        else "rowqa"
        if fresh
        else "qa"
    )
    rows = []
    # Left pad context, left pad question for fixed width.
    blank = ids(" ")[0]
    for g in range(10):
        for t in range(4):
            ps = []
            keys = []
            for c, items in pool[4 * g : 4 * g + 4]:
                key, q = items[t]
                ps.append([blank] * (256 - len(c)) + c + [blank] * (64 - len(q)) + q)
                keys.append(key)
            assert len(ps) == 4
            rows.append(
                {"ps": ps, "keys": keys, "turn": t, "group": g, "l": 320, "s": 64}
            )
    blob = json.dumps(rows).encode()
    Path(f"build/guard-{name}.gz").write_bytes(gzip.compress(blob, mtime=0))
    Path(
        f"results/dispatch/{name}.json"
        if next_set
        else "results/rowtest/rowqa.json"
        if fresh
        else "results/guard/qa.json"
    ).write_bytes(
        (
            json.dumps(
                {
                    "sha256": hashlib.sha256(blob).hexdigest(),
                    "rows": [{k: v for k, v in r.items() if k != "ps"} for r in rows],
                },
                indent=2,
            )
            + "\n"
        ).encode()
    )


if __name__ == "__main__":
    build(
        Path(sys.argv[1]),
        "fresh" in sys.argv[2:],
        "serve22"
        if "serve22" in sys.argv[2:]
        else "audit"
        if "audit" in sys.argv[2:]
        else "hold"
        if "hold" in sys.argv[2:]
        else False,
    )
