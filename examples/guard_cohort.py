"""Construct a new paired, token-budget-matched SQuAD test and two GSM8K splits."""

import gzip
import hashlib
import json
import sys
from pathlib import Path


def make(root):
    from guard_qa import build

    target = Path("results/dispatch")
    target.mkdir(exist_ok=True)
    build(root, True, True)
    convert(root, "next")
    build_pairs()


def convert(root, split):
    from tokenizers import Tokenizer

    target = Path("results/dispatch")
    d = json.loads(Path("build/stability/squad.json").read_bytes())
    lookup = {
        q["id"]: (p["context"], q["question"])
        for doc in d["data"]
        for p in doc["paragraphs"]
        for q in p["qas"]
    }
    tok = Tokenizer.from_file(str(root / "SmolLM2-135M-Instruct/tokenizer.json"))
    data = json.loads(gzip.decompress(Path(f"build/guard-{split}.gz").read_bytes()))
    blank = tok.encode(" ", add_special_tokens=False).ids[0]
    truncated = set()
    for r in data:
        for i, k in enumerate(r["keys"]):
            text, q = lookup[k]
            a = tok.encode(text, add_special_tokens=False).ids
            b = tok.encode(
                "\nQuestion: " + q + "\nAnswer:", add_special_tokens=False
            ).ids
            if len(a) > 256:
                truncated.add(text)
            assert len(b) <= 64
            r["ps"][i] = ([blank] * 256 + a)[-256:] + [blank] * (64 - len(b)) + b
    blob = json.dumps(data).encode()
    Path(f"build/guard-{split}-smol.gz").write_bytes(gzip.compress(blob, mtime=0))
    (target / f"{split}-smol.json").write_bytes(
        (
            json.dumps(
                {
                    "sha256": hashlib.sha256(blob).hexdigest(),
                    "truncated_passages": len(truncated),
                },
                indent=2,
            )
            + "\n"
        ).encode()
    )


def build_pairs():
    for name in ("wide", "small"):
        rows = []
        for key in (name, "fresh-" + name):
            rows.extend(
                json.loads(gzip.decompress(Path(f"build/guard-{key}.gz").read_bytes()))[
                    :56
                ]
            )
        Path(f"build/guard-dir-{name}.gz").write_bytes(
            gzip.compress(json.dumps(rows).encode(), mtime=0)
        )


def reduce_width():
    data = json.loads(gzip.decompress(Path("build/guard-dir-wide.gz").read_bytes()))
    for r in data:
        width = max(1, 4096 // r["l"])
        r["ps"] = r["ps"][:width]
        r["keys"] = r["keys"][:width]
    blob = json.dumps(data).encode()
    Path("build/guard-dir-reduced.gz").write_bytes(gzip.compress(blob, mtime=0))
    meta = {
        "sha256": hashlib.sha256(blob).hexdigest(),
        "rows": [{k: v for k, v in r.items() if k != "ps"} for r in data],
    }
    Path("results/dispatch/reduced.json").write_bytes(
        (json.dumps(meta, indent=2) + "\n").encode()
    )


if __name__ == "__main__":
    make(Path(sys.argv[1]))
