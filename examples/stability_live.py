"""Matched, non-streaming study. Run via cache_server.py adaptive after stability_data.py."""
import json
import random
import re
import string
import sys
import time
import urllib.request
from dataclasses import asdict
from pathlib import Path

from stability_policy import fit, guarded, margin

ROOT = Path(__file__).resolve().parents[1]


def score(item, text):
    if item["group"] == "stress":
        return None
    if item["group"] == "gsm":
        nums = re.findall(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
        return int(bool(nums) and nums[0] == item["gold"][0])

    def norm(s):
        s = s.lower().translate(str.maketrans("", "", string.punctuation))
        return " ".join(re.sub(r"\b(a|an|the)\b", " ", s).split())
    return int(any(norm(text.split("\n")[0]) == norm(g) for g in item["gold"]))


def run(base, mode, model):
    data = json.loads((ROOT / "build/stability/inputs.json").read_text())
    dest = ROOT / "results/stability"
    dest.mkdir(parents=True, exist_ok=True)
    rng = random.Random(429)
    with urllib.request.urlopen(base + "/version", timeout=10) as response:
        version = json.load(response)
    report = dict(model=model, mode=mode, version=version, rows=[])
    rows = report["rows"]
    policy = None

    def send(item, ids, salt, prime=False, detail=False):
        start = time.perf_counter()
        body = dict(prompt=ids, model="kv-probe", temperature=0, max_tokens=1 if prime else 8,
                    cache_salt=salt, return_token_ids=True)
        if detail:
            body.update(logprobs=2, return_tokens_as_token_ids=True)
        request = urllib.request.Request(base + "/v1/completions", json.dumps(body).encode(),
                                         {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=180) as f:
            ans = json.load(f)
        ch = ans["choices"][0]
        if ch["prompt_token_ids"] != ids:
            raise ValueError("different input")
        hits = ans["usage"]["prompt_tokens_details"]["cached_tokens"]
        row = dict(hits=hits, ids=ch["token_ids"])
        if detail:
            top = ch["logprobs"]["top_logprobs"]
            row["gaps"] = [margin(t) for t in top]
            if len(top) != len(row["ids"]):
                raise ValueError("missing step")
        row["ms"] = round(1000 * (time.perf_counter() - start), 5)
        row["score"] = score(item, ch["text"])
        return row

    if mode == "adaptive_inv":
        # Fixed subsample, independent of outputs. One item per SQuAD article.
        sample = []
        for group in ("squad", "gsm", "stress"):
            seen = set()
            for item in data:
                if (item["split"] == "test" and item["group"] == group
                        and item["cluster"] not in seen and len(seen) < 36):
                    sample.append(item)
                    seen.add(item["cluster"])
        rng.shuffle(sample)
        data = sample
    for i, item in enumerate(data):
        ids, prefix = item["ids"], item["prefix"]
        row = {k: v for k, v in item.items() if k not in ("gold", "ids")}
        row["tokens"] = len(ids)
        if i == 0:
            for j in range(4):
                send(item, ids, f"init-{j}", detail=j%2 == 0)
        if mode == "adaptive" and item["split"] == "test" and policy is None:
            policy = fit(rows)
            report["policy"] = asdict(policy)
            print(report["policy"], flush=True)

        def prime(key):
            row[key+"_prime_ms"] = send(item, ids[:prefix]+[100], key, prime=True)["ms"]

        def checked(key, hits, detail=False):
            result = send(item, ids, key, detail=detail)
            if result["hits"] != hits:
                raise ValueError(f"expected {hits}, observed {result['hits']}")
            return result

        def probe():
            row["probe"] = checked(f"probe-{i}", prefix, True)
            return row["probe"]

        def cold_retry():
            row["recompute"] = checked(f"retry-{i}", 0)
            return row["recompute"]

        order = ["cold", "warm"] if mode == "adaptive_inv" else ["cold", "warm", "gate"]
        rng.shuffle(order)
        row["order"] = order
        for arm in order:
            if arm == "cold":
                row["cold"] = checked(f"cold-{i}", 0)
            elif arm == "warm":
                prime(f"plain-{i}")
                row["warm"] = checked(f"plain-{i}", prefix)
            else:
                prime(f"probe-{i}")
                if policy is None:
                    probe()
                    continue
                # Post-check arm always probes. For rejected traffic the joint policy
                # issues a separate zero-hit request; no cold answer enters a decision.
                if not policy.admit(item["group"], prefix):
                    probe()
                start = time.perf_counter()
                action, final = guarded(policy, item["group"], prefix, probe, cold_retry)
                row["gate_ms"] = round(1000 * (time.perf_counter()-start), 5)
                row["action"] = action
                row["final_ids"] = final["ids"]
                row["final_score"] = final["score"]
        rows.append(row)
        if (i+1)%12 == 0 or i+1 == len(data):
            print(mode, i+1, flush=True)
            tmp = dest / (mode+".tmp")
            tmp.write_text(json.dumps(report), encoding="utf8")
            tmp.replace(dest / (mode+".json"))


if __name__ == "__main__":
    run(*sys.argv[1:])
