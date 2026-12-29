"""Build deterministic local inputs without publishing benchmark text."""
import hashlib
import json
import os
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "build/stability"


def verified(name, sha):
    raw = (DATA / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError(f"wrong dataset snapshot: {name}")
    return raw.decode("utf8")


def prepare():
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(Path(os.environ["VLLM_MODEL"]) / "tokenizer.json"))

    def encode(text):
        return tok.encode(text, add_special_tokens=False).ids

    articles = json.loads(verified("dev.json",
        "95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9"))["data"]
    math = [json.loads(s) for s in verified("gsm.jsonl",
        "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14").splitlines()]
    rng = random.Random(20261229)
    rows = []

    def add(group, key, cluster, split, ids, prefix, gold):
        assert prefix > 0 and prefix % 64 == 0 and prefix < len(ids) <= 2039
        rows.append(dict(group=group, key=key, cluster=cluster, split=split, ids=ids,
                         prefix=prefix, gold=gold))

    for rank, i in enumerate(rng.sample(range(48), 48)):
        paragraphs = articles[i]["paragraphs"]
        found = 0
        for j in rng.sample(range(len(paragraphs)), len(paragraphs)):
            p = paragraphs[j]
            ctx = "Answer with a short span from this passage.\n" + p["context"] + "\n"
            prefix = len(encode(ctx)) // 64 * 64
            if not 64 <= prefix <= 1536:
                continue
            qa = p["qas"][0]
            ids = encode(ctx + "Question: " + qa["question"] + "\nAnswer:")
            add("squad", qa["id"], f"article-{i}", "cal" if rank < 12 else "test",
                ids, prefix, [a["text"] for a in qa["answers"]])
            found += 1
            if found == 3:
                break
        assert found == 3

    def numeric(item):
        return item["answer"].split("####")[-1].strip().replace(",", "")

    # Reserve 32 exemplars, disjoint from every evaluation question.
    demos = "Write only the final number.\n"
    for item in math[:32]:
        new = demos + "Q: " + item["question"] + "\nA: " + numeric(item) + "\n"
        if len(encode(new)) > 1600:
            break
        demos = new
    prefix = len(encode(demos)) // 64 * 64
    for rank, i in enumerate(rng.sample(range(32, len(math)), 144)):
        ids = encode(demos + "Q: " + math[i]["question"] + "\nA:")
        add("gsm", str(i), f"gsm-{i}", "cal" if rank < 36 else "test", ids, prefix, [numeric(math[i])])

    # Unseen IDs, same template as the historical stress test. No natural-language gold.
    for i in range(144):
        text = f"Document {100+i}. " + "Preserve units and report cache evidence. " * 42
        ids = encode(text + f"Question {i%3}: define TTFT.")
        add("stress", str(100+i), f"stress-{i}", "cal" if i < 36 else "test", ids, 256, [])
    rng.shuffle(rows)
    rows.sort(key=lambda r: r["split"])
    (DATA / "inputs.json").write_text(json.dumps(rows), encoding="utf8")
    print(len(rows), prefix, max(len(r["ids"]) for r in rows))


if __name__ == "__main__":
    prepare()
