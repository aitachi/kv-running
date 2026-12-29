"""Qwen2.5 7B, fixed-token controlled replay. A group has B source batches of B lanes."""

import os

os.environ.update(
    HF_HUB_OFFLINE="1",
    VLLM_ENABLE_V1_MULTIPROCESSING="0",
    VLLM_USE_V2_MODEL_RUNNER="0",
    VLLM_BATCH_INVARIANT="0",
    VLLM_USE_FLASHINFER_SAMPLER="0",
    TOKENIZERS_PARALLELISM="false",
)
import gzip
import hashlib
import json
import random
import sys
import time
from pathlib import Path

import torch
import vllm
from shape_plan import build
from vllm import LLM, SamplingParams

# B, exact prompt length, exact decode length, independent windows
GRID = [
    (2, 512, 32, 4),
    (4, 512, 32, 4),
    (8, 512, 32, 4),
    (2, 2048, 128, 3),
    (4, 2048, 128, 3),
    (8, 2048, 128, 2),
    (4, 4096, 128, 2),
    (2, 8192, 256, 3),
]
MODES = ("full", "subset", "slot", "pack", "half", "reverse")


def workload(data, b, size, start):
    context = data["context"]
    smooth = (context * (1 + size // len(context)))[:size]
    prompts, keys = [], []
    for pos in range(start, start + b * b):
        key, tail = data["prompts"][pos % len(data["prompts"])]
        assert len(tail) < size
        prompts.append(smooth[: size - len(tail)] + tail)
        keys.append(key)
    return [prompts[i : i + b] for i in range(0, b * b, b)], keys


def make_jobs(group, chosen, mode):
    b = len(group)
    # A permutation of the source lanes. In the pack arm each keeps its lane.
    if mode in ("full", "subset", "slot"):
        for i, row in enumerate(group):
            prompts, indices = build(row, [chosen[i]], mode)
            yield prompts, [(i, indices[0])]
    else:
        which = sorted(range(b), key=lambda i: chosen[i], reverse=mode == "reverse")
        chunk = b // 2 if mode == "half" else b
        for i in range(0, b, chunk):
            rows = which[i : i + chunk]
            yield (
                [group[j][chosen[j]] for j in rows],
                [(j, k) for k, j in enumerate(rows)],
            )


def run(model, filename, target):
    with gzip.open(filename, "rt") as f:
        data = json.load(f)
    if (
        hashlib.sha256((Path(model) / "tokenizer.json").read_bytes()).hexdigest()
        != "c0382117ea329cdf097041132f6d735924b697924d6f6fc3945713e96ce87539"
    ):
        raise ValueError("tokenizer")
    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "torch": torch.__version__,
        "gpu": torch.cuda.get_device_name(),
        "dtype": "float16",
        "rows": [],
    }
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=8704,
        max_num_seqs=8,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=304,
        gpu_memory_utilization=0.92,
        enable_prefix_caching=True,
        async_scheduling=False,
        disable_log_stats=True,
        generation_config="vllm",
        compilation_config={
            "mode": 0,
            "cudagraph_mode": "FULL_DECODE_ONLY",
            "cudagraph_capture_sizes": [1, 2, 4, 8],
        },
    )
    counter = 0

    def issue(prompts, n):
        nonlocal counter
        counter += 1
        opts = SamplingParams(
            temperature=0.0, max_tokens=n, ignore_eos=True, detokenize=False
        )
        ans = llm.generate(
            [
                {"prompt_token_ids": p, "cache_salt": f"run-{counter}-{j}"}
                for j, p in enumerate(prompts)
            ],
            opts,
            use_tqdm=False,
        )
        if any(
            x.num_cached_tokens != 0 or len(x.outputs[0].token_ids) != n for x in ans
        ):
            raise ValueError("exposure")
        return [list(x.outputs[0].token_ids) for x in ans]

    for b in [1, 2, 4, 8]:
        issue([[17] * 512] * b, 8)
    start = 0
    rnd = random.Random(9923)
    for b, size, n, windows in GRID:
        for rep in range(windows):
            group, keys = workload(data, b, size, start)
            start += b * b
            pos = list(range(b))
            rnd.shuffle(pos)
            order = list(MODES)
            rnd.shuffle(order)
            row = {
                "b": b,
                "size": size,
                "n": n,
                "rep": rep,
                "keys": keys,
                "chosen": pos,
                "order": order,
            }
            for mode in order:
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                t = time.perf_counter()
                outputs = [None] * b
                steps = []
                for prompts, dests in make_jobs(group, pos, mode):
                    ans = issue(prompts, n)
                    for i, j in dests:
                        outputs[i] = ans[j]
                    blocks = sum((len(p) + n - 1 + 63) // 64 for p in prompts)
                    steps.append([len(prompts), sum(map(len, prompts)), blocks])
                torch.cuda.synchronize()
                ms = round(1000 * (time.perf_counter() - t), 4)
                assert all(outputs)
                row[mode] = {
                    "ids": outputs,
                    "ms": ms,
                    "steps": steps,
                    "peak": torch.cuda.max_memory_allocated(),
                }
                print("arm", b, size, n, rep, mode, ms, flush=True)
            report["rows"].append(row)
            tmp = Path(target + ".tmp")
            tmp.write_text(json.dumps(report))
            tmp.replace(target)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
