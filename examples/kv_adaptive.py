"""Projection-specific prefill padding with synthetic offline probes. Run in isolation."""

import gzip
import json
import os
import random
import sys
import time
from pathlib import Path

os.environ.update(
    HF_HUB_OFFLINE="1",
    VLLM_USE_V2_MODEL_RUNNER="0",
    VLLM_ENABLE_V1_MULTIPROCESSING="0",
    VLLM_USE_FLASHINFER_SAMPLER="0",
    VLLM_BATCH_INVARIANT=str(int(sys.argv[-1] == "bi")),
    TOKENIZERS_PARALLELISM="false",
)
import torch
import vllm
from vllm import LLM, SamplingParams


def linears(block):
    return {
        "qkv": block.self_attn.qkv_proj,
        "o": block.self_attn.o_proj,
        "up": block.mlp.gate_up_proj,
        "down": block.mlp.down_proj,
    }


@torch.inference_mode()
def profile(block, grid):
    result = {}
    g = torch.Generator(device="cuda").manual_seed(122)
    for key, m in linears(block).items():
        width = m.weight.shape[1]
        sentinel = torch.randn(
            (32, width), device="cuda", dtype=m.weight.dtype, generator=g
        )
        cache = {}

        def probe(n, cache=cache, m=m, sentinel=sentinel):
            if n not in cache:
                x = torch.nn.functional.pad(sentinel, (0, 0, 0, n - 32))
                cache[n] = m(x)[0][:32].clone()
            return cache[n]

        for b, l, s, count in grid:
            ref = probe(b * l)
            for n in (b * s, b * (l - s + 1)):
                options = sorted(
                    {
                        n,
                        min(n + 32, b * l),
                        min(n + 64, b * l),
                        min(n + 128, b * l),
                        min(n + 256, b * l),
                        min(n + 512, b * l),
                    }
                )
                scores = {k: int(torch.count_nonzero(probe(k) != ref)) for k in options}
                chosen = min(options, key=lambda k: (scores[k], k))
                result.setdefault(f"{b * l}/{n}", {})[key] = {
                    "scores": scores,
                    "chosen": chosen,
                }
    return result


def padded(fn, n, target):
    def forward(x):
        if x.shape[0] != n:
            return fn(x)
        y, bias = fn(torch.nn.functional.pad(x, (0, 0, 0, target - n)))
        return y[:n], bias

    return forward


def main(model, src, dest, mode):
    bi = mode == "bi"
    with gzip.open(src, "rt") as f:
        data = json.load(f)
    long = 6144 if "Smol" in model else 8192
    grid = [
        (4, 512, 256, 32),
        (4, 2048, 320, 32),
        (4, 4096, 384, 32),
        (2, long, 256, 16),
        (2, 2048, 192, 16),
    ]
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=long + 64,
        max_num_seqs=4,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=304,
        gpu_memory_utilization=0.81 if "7B" in model else 0.72,
        enable_prefix_caching=True,
        async_scheduling=False,
        disable_log_stats=True,
        generation_config="vllm",
        compilation_config={
            "mode": 0,
            "cudagraph_mode": "FULL_DECODE_ONLY",
            "cudagraph_capture_sizes": [1, 2, 4],
        },
    )
    runner = llm.llm_engine.engine_core.engine_core.model_executor.driver_worker.worker.model_runner
    layers = runner.get_model().model.layers
    groups = [linears(layer) for layer in layers]

    def call(ps, tag, n, hit, policy="hot", full=0):
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        t = time.perf_counter()
        undo = []
        try:
            if policy not in ("hot", "cold"):
                count = len(ps) * (len(ps[0]) - hit)
                for key, plan in plans[f"{full}/{count}"].items():
                    target = (
                        plan["chosen"] if policy != "blind" else min(full, count + 64)
                    )
                    if target == count:
                        continue
                    for group in groups[:1] if policy == "first" else groups:
                        m = group[key]
                        undo.append((m, m.forward))
                        m.forward = padded(m.forward, count, target)
            outputs = llm.generate(
                [
                    {"prompt_token_ids": p, "cache_salt": f"{tag}-{i}"}
                    for i, p in enumerate(ps)
                ],
                SamplingParams(
                    temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
                ),
                use_tqdm=False,
            )
        finally:
            for m, fn in undo:
                m.forward = fn
        torch.cuda.synchronize()
        elapsed = (time.perf_counter() - t) * 1e3
        assert all(
            x.num_cached_tokens == hit and len(x.outputs[0].token_ids) == n
            for x in outputs
        )
        return {
            "ids": [list(x.outputs[0].token_ids) for x in outputs],
            "ms": elapsed,
            "mib": torch.cuda.max_memory_allocated() / 2**20,
            "hit": hit,
            "patched": len(undo),
        }

    for b in (2, 4):
        call([[17] * 128] * b, f"warm{b}", 4, 0)
    t = time.perf_counter()
    plans = {} if bi else profile(layers[0], grid)
    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "mode": mode,
        "profile_ms": 1000 * (time.perf_counter() - t),
        "plans": plans,
        "batches": [],
    }
    print("profile", plans, flush=True)
    rng = random.Random(931)
    off = 0
    for b, l, s, count in grid:
        for j in range(0, count, b):
            rows = data["tails"][off : off + b]
            ps = [data["base"][: l - len(t)] + t for _, t in rows]
            assert all(len(x) == l for x in ps)
            order = (
                ["cold", "hot"]
                if bi
                else ["cold", "hot", "adaptive", "first", "blind", "suffix"]
            )
            rng.shuffle(order)
            row = {"b": b, "l": l, "s": s, "keys": [k for k, _ in rows], "order": order}
            for policy in order:
                tag = f"{off}-{policy}"
                hit = 0 if policy == "cold" else l - s
                prime = (
                    call(
                        [x[:hit] + [100] for x in ps],
                        tag,
                        1,
                        0,
                        "hot" if policy == "suffix" else policy,
                        l * b,
                    )
                    if hit
                    else None
                )
                y = call(ps, tag, 32, hit, policy, l * b)
                if prime:
                    del prime["ids"]
                row[policy] = dict(**y, prime=prime)
            report["batches"].append(row)
            off += b
            print("done", off, l, flush=True)
            tmp = Path(dest + ".tmp")
            tmp.write_text(json.dumps(report, allow_nan=False))
            tmp.replace(dest)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
