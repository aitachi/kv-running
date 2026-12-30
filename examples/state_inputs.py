"""Build matched held-out prompts from three domains without executing any source."""

import gzip
import hashlib
import json
import random
import subprocess
import sys
from pathlib import Path

from tokenizers import Tokenizer


def main(root):
    rng = random.Random(64029)
    exclude = {
        k
        for x in json.loads(gzip.decompress(Path("build/dec-q05.gz").read_bytes()))
        for k in x["keys"]
    }
    enc = {
        k: Tokenizer.from_file(str(Path(root) / name / "tokenizer.json"))
        for k, name in [
            ("q05", "Qwen2.5-0.5B-Instruct"),
            ("smol", "SmolLM2-135M-Instruct"),
        ]
    }
    used = {
        i
        for i, _ in json.loads(
            gzip.decompress(Path("build/online-q05.gz").read_bytes())
        )["tails"]
    }
    math = [
        (f"math-{i}", "Question: " + json.loads(t)["question"] + "\nAnswer:")
        for i, t in enumerate(
            Path("build/train.jsonl").read_text(encoding="utf8").splitlines()
        )
        if i not in used
    ]
    qa = [
        (q["id"], p["context"] + "\nQuestion: " + q["question"] + "\nAnswer:")
        for a in json.loads(
            Path("build/stability/squad.json").read_text(encoding="utf8")
        )["data"]
        for p in a["paragraphs"]
        for q in p["qas"][:1]
    ]
    code = []
    rev = "5e89c49fcf67bdcf8bbae923fe176b5db70134b0"
    for f in subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", rev, "examples"], text=True
    ).splitlines():
        if not f.endswith(".py"):
            continue
        lines = (
            subprocess.check_output(["git", "show", rev + ":" + f])
            .decode("utf-8-sig")
            .splitlines()
        )
        for n in range(15, len(lines), 16):
            code.append(
                (
                    f + "@" + str(n),
                    "Continue this Python code:\n"
                    + "\n".join(lines[n - 15 : n])
                    + "\n",
                )
            )
    grid = (
        [(4, 512, 256)] * 4
        + [(4, 2048, 320)] * 3
        + [(2, 4096, 256), (1, 8192, 256), (1, 8192, 384)]
    )
    docs = {k: [] for k in enc}
    for title, items in [("math", math), ("reading", qa), ("python", code)]:
        rng.shuffle(items)
        pool = []
        for id_, text in items:
            if id_ in exclude:
                continue
            tokens = {
                k: e.encode("\n" + text, add_special_tokens=False).ids
                for k, e in enc.items()
            }
            if (
                max(map(len, tokens.values())) <= 248
                and min(map(len, tokens.values())) >= 24
            ):
                pool.append((id_, tokens))
            if len(pool) >= 180:
                break
        assert len(pool) >= 160
        for k in enc:
            base = [t for _, v in pool[32:] for t in v[k]]
            assert len(base) >= 8192
            off = 0
            for b, l, s in grid:
                rows = pool[off : off + b]
                docs[k].append(
                    {
                        "domain": title,
                        "keys": [id_ for id_, _ in rows],
                        "l": l,
                        "s": s,
                        "ps": [base[: l - len(v[k])] + v[k] for _, v in rows],
                    }
                )
                off += b
    order = list(range(len(docs["q05"])))
    rng.shuffle(order)
    for k, v in docs.items():
        raw = json.dumps([v[i] for i in order]).encode()
        Path("build/state-" + k + ".gz").write_bytes(gzip.compress(raw, mtime=0))
        print(k, len(v), hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
