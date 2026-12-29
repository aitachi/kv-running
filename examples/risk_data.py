"""Build a frozen disjoint GSM8K workload and public arrival offsets."""

import gzip
import hashlib
import json
import random
import sys
from datetime import datetime
from pathlib import Path

from tokenizers import Tokenizer


def build(src, trace, model, dest):
    raw = Path(src).read_bytes()
    assert (
        hashlib.sha256(raw).hexdigest()
        == "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
    )
    items = [json.loads(x) for x in raw.splitlines()]
    old = set(random.Random(20261230).sample(range(96, len(items)), 512))
    pool = [i for i in range(96, len(items)) if i not in old]
    rng = random.Random(711)
    rng.shuffle(pool)
    tok = Tokenizer.from_file(str(Path(model) / "tokenizer.json"))

    def enc(x):
        return tok.encode(x, add_special_tokens=False).ids

    base = enc(
        "Solve the final problem. Explain step by step.\n"
        + "".join(
            "Question: " + x["question"] + "\nSolution: " + x["answer"] + "\n"
            for x in items[:96]
        )
    )
    tails = [
        (
            k,
            enc(
                "\nQuestion: "
                + items[k]["question"]
                + "\nSolution: Let's think step by step."
            ),
        )
        for k in pool
    ]
    tails = [x for x in tails if len(x[1]) <= 256][:272]
    times = [
        datetime.fromisoformat(s.split(",")[0][:26])
        for s in Path(trace).read_text().splitlines()[1:880]
    ]
    assert len(times) == 879
    i = min(range(len(times) - 127), key=lambda j: times[j + 127] - times[j])
    arrivals = [
        round((t - times[i]).total_seconds() * 1000, 3) for t in times[i : i + 128]
    ]
    with gzip.open(dest, "wt") as f:
        json.dump(
            {
                "model": Path(model).name,
                "base": base,
                "tails": tails,
                "start": i,
                "arrivals": arrivals,
            },
            f,
        )


if __name__ == "__main__":
    build(*sys.argv[1:])
