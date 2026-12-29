"""Controlled serial ablations. Only use the dedicated local server launched by cache_server.py."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def snapshot(base):
    if __package__:
        from .vllm_service_lab import metric_value
    else:
        from vllm_service_lab import metric_value
    with urllib.request.urlopen(base + "/metrics", timeout=10) as f:
        text = f.read().decode()
    return {key: metric_value(text, "vllm:" + key)
            for name in ("time_to_first_token", "request_prefill_time", "request_decode_time")
            for key in (name + "_seconds_sum", name + "_seconds_count")}


def prompt(d, q):
    return f"Document {d}. " + "Preserve units and report cache evidence. " * 42 + f"Question {q}: define TTFT."


def run(base, mode, model):
    def call(data):
        req = urllib.request.Request(base + "/v1/completions", json.dumps(data).encode(),
                                     {"Content-Type": "application/json"})
        start = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=180) as f:
                data = json.load(f)
        except urllib.error.HTTPError as e:
            raise RuntimeError(e.read().decode()) from e
        return data, (time.perf_counter() - start) * 1000

    def send(tokens, salt, detail=False, n=4):
        params = dict(model="kv-probe", prompt=tokens, max_tokens=n, temperature=0.0,
                      return_token_ids=True, cache_salt=salt)
        if detail:
            params.update(logprobs=5, return_tokens_as_token_ids=True)
        data, elapsed = call(params)
        c = data["choices"][0]
        u = data["usage"]
        cached = (u.get("prompt_tokens_details") or {}).get("cached_tokens")
        if cached is None and mode not in ("off", "chunked", "invariant_off"):
            raise ValueError("missing usage")
        if isinstance(tokens, list) and c["prompt_token_ids"] != tokens:
            raise ValueError("changed prompt")
        row = dict(ms=round(elapsed, 4), cached=cached, tokens=u["prompt_tokens"],
                   ids=c["token_ids"], text=c["text"])
        if detail:
            row["top"] = c["logprobs"]["top_logprobs"]
        return row, c["prompt_token_ids"]

    with urllib.request.urlopen(base + "/version", timeout=5) as f:
        version = json.load(f)
    out = Path(os.getenv("KV_PROBE_DIR", ROOT / "results" / "ablation"))
    out.mkdir(exist_ok=True, parents=True)
    data = dict(mode=mode, model=model, version=version, probes=[], trials=[])

    def save():
        (out / f"{mode}.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")

    _, target = send(prompt(6, 2), "init")
    data["target"] = target
    for rep in range(3):
        for hit in (0, 64, 128, 192, 256):
            salt = f"probe-{rep}-{hit}"
            if hit:
                send(target[:hit] + [100], salt, n=1)
            row, _ = send(target, salt, True)
            data["probes"].append(dict(rep=rep, requested=hit, **row))
    save()
    jobs = [(d, q) for q in range(3) for d in range(12)]
    data["initial"] = snapshot(base)
    for trial, policy in enumerate("ABBA" * 3):
        rows = []
        for d, q in (jobs if policy == "A" else sorted(jobs)):
            row, ids = send(prompt(d, q), f"trial-{trial}")
            if (d, q) == (6, 2) and ids != target:
                raise ValueError("target changed")
            rows.append(dict(job=[d, q], **row))
        data["trials"].append(dict(policy=policy, rows=rows, metrics=snapshot(base)))
        save()
        print(mode, trial, sum(r["cached"] or 0 for r in rows), sum(r["ms"] for r in rows), flush=True)

    if mode == "large":
        # Matched cold and warm requests; identical priming work precedes each measurement.
        # Changing only the salt makes the same resident pages unavailable to cold controls.
        sweep = []
        for rep in range(6):
            lengths = (64, 256, 512, 1024, 1536, 1920)
            for n in (lengths if rep % 2 == 0 else reversed(lengths)):
                tokens = (target[:256] * 8)[:n] + target[256:]
                for warm in ((False, True) if rep % 2 == 0 else (True, False)):
                    key = f"sweep-{rep}-{n}-{warm}"
                    send(tokens[:n] + [100], key, n=1)
                    row, _ = send(tokens, key if warm else key + "-cold")
                    if row["cached"] != (n if warm else 0):
                        raise ValueError("incorrect cache exposure")
                    sweep.append(dict(rep=rep, prefix=n, warm=warm, **row))
        (out / "lengths.json").write_text(json.dumps(sweep, indent=2), encoding="utf8")


if __name__ == "__main__":
    run(*sys.argv[1:])
