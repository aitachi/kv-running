"""Offline answer extraction sensitivity. No postprocessing during service."""

import hashlib
import json
import re
import string
import sys
from collections import Counter
from pathlib import Path

from .guard_rowaudit import D, read


def norm(s):
    return re.sub(
        r"\b(a|an|the)\b",
        " ",
        s.lower().translate(str.maketrans("", "", string.punctuation)),
    ).split()


def score(s, gold):
    x = norm(s)

    def f(y):
        return (
            2 * sum((Counter(x) & Counter(y)).values()) / (len(x) + len(y))
            if x or y
            else 1
        )

    return max(f(norm(t)) for t in gold)


def evaluate(tok):
    from tokenizers import Tokenizer

    source = Path("build/stability/squad.json").read_bytes()
    tokenizer = Tokenizer.from_file(str(tok))
    gold = {
        q["id"]: [a["text"] for a in q["answers"]]
        for d in json.loads(source)["data"]
        for p in d["paragraphs"]
        for q in p["qas"]
    }
    rows = read("rowqa")["rows"]
    out = {}
    for r in read("http")["rows"]:
        byid = out.setdefault(r["arm"], {})
        for x in r["groups"]:
            for key, ids in zip(rows[x["idx"]]["keys"], x["final"], strict=True):
                text = tokenizer.decode(ids, skip_special_tokens=True).strip()
                pair = [score(z, gold[key]) for z in (text.split("\n")[0], text)]
                assert byid.setdefault(key, pair) == pair
    assert all(len(v) == 160 for v in out.values())
    return {
        "source": hashlib.sha256(source).hexdigest(),
        "tokenizer": hashlib.sha256(tok.read_bytes()).hexdigest(),
        "scores": out,
    }


if __name__ == "__main__":
    (D / "quality.json").write_bytes(
        (json.dumps(evaluate(Path(sys.argv[1])), indent=2) + "\n").encode()
    )
