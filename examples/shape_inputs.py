"""Build an ID-only public workload. Does not require model weights."""

import gzip
import hashlib
import json
import random
import sys
from pathlib import Path

from tokenizers import Tokenizer


def prepare(src, tokenizer, dest):
    raw = Path(src).read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
    ):
        raise ValueError("unexpected GSM8K snapshot")
    data = [json.loads(s) for s in raw.decode().splitlines()]
    tok = Tokenizer.from_file(tokenizer)

    def encode(s):
        return tok.encode(s, add_special_tokens=False).ids

    context = encode(
        "Use examples to solve the last question. Show detailed reasoning.\n"
        + "".join(
            "Question: " + x["question"] + "\nSolution: " + x["answer"] + "\n"
            for x in data[:96]
        )
    )
    ids = random.Random(20261230).sample(range(96, len(data)), 512)
    prompts = [
        [
            i,
            encode(
                "\nQuestion: "
                + data[i]["question"]
                + "\nSolution: Let's think step by step."
            ),
        ]
        for i in ids
    ]
    with gzip.open(dest, "wt") as f:
        json.dump({"context": context, "prompts": prompts}, f)


if __name__ == "__main__":
    prepare(*sys.argv[1:])
