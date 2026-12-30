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
from kv_adaptive import linears, padded, profile
from vllm import LLM, SamplingParams


def main(model, src, dest, mode, calibration=None):
    assert mode in ("std", "wide", "bi", "rank")
    with gzip.open(src, "rt") as f:
        data = json.load(f)
    if calibration and mode != "rank":
        assert mode == "std"
        grid = [(4, 512, 256), (4, 2048, 320)]
        data["tails"] = data["tails"][28:32] + data["tails"][60:64]
    else:
        grid = data["grid"]
    long = 4096
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=long + 64,
        max_num_seqs=4,
        max_num_batched_tokens=8192,
        block_size=64,
        num_gpu_blocks_override=304 if mode == "wide" else 144,
        gpu_memory_utilization=0.76 if "7B" in model else 0.72,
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

    from vllm.v1.sample.sampler import Sampler

    native = Sampler.greedy_sample
    history = []

    def monitor(scores):
        first = native(scores)
        top = scores.topk(2, dim=1).values
        history.append((first.clone(), top[:, 0] - top[:, 1]))
        return first

    for b in (2, 4):
        call([[17] * 128] * b, f"warm{b}", 4, 0)
    t = time.perf_counter()
    plans = (
        profile(layers[0], sorted({(b, l, s, 0) for b, l, s in grid}))
        if mode == "std"
        else {}
    )
    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "mode": mode,
        "profile_ms": (time.perf_counter() - t) * 1e3,
        "plans": plans,
        "batches": [],
    }
    budget = (
        json.loads(Path(calibration).read_text())["batches"][49]["budget"]
        if calibration
        else 0.0
    )
    if mode == "rank":
        from online_audit import score

        frozen = json.loads(Path(calibration).read_text())["batches"][:49]
        assert len(frozen) == 49
        budget = max(
            [min(map(min, r["watch"]["gaps"])) if score(r)[1] else -1 for r in frozen]
        )
    off = 0
    rng = random.Random(919)
    for i, (b, l, s) in enumerate(grid, 49 if calibration and mode != "rank" else 0):
        tails = data["tails"][off : off + b]
        off += b
        if i < 49 and mode != "std":
            continue
        ps = [data["base"][: l - len(t)] + t for _, t in tails]
        order = (
            ["cold", "hot"]
            if mode != "std"
            else (["cold", "watch"] if i < 49 else ["cold", "hot", "watch", "adaptive"])
        )
        if mode == "rank":
            order = ["hot", "watch", "cold"]
        rng.shuffle(order)
        row = {
            "b": b,
            "l": l,
            "s": s,
            "i": i,
            "keys": [k for k, t in tails],
            "order": order,
            "budget": budget if mode in ("std", "rank") else None,
        }
        for policy in order:
            tag = f"{i}-{policy}"
            h = 0 if policy == "cold" else l - s
            fn = "adaptive" if policy == "adaptive" else "hot"
            prime = (
                call([p[:h] + [100] for p in ps], tag, 1, 0, fn, l * b) if h else None
            )
            if prime:
                del prime["ids"]
            if policy == "watch":
                start = time.perf_counter()
                history.clear()
                Sampler.greedy_sample = staticmethod(monitor)
                try:
                    y = call(ps, tag, 32, h)
                finally:
                    Sampler.greedy_sample = staticmethod(native)
                ys, g = [torch.stack(x).T.tolist() for x in zip(*history)]
                assert y["ids"] == ys
                alarm = [min(r) <= budget for r in g]
                retry = (
                    call(ps, tag + "-retry", 32, 0) if i >= 49 and any(alarm) else None
                )
                y.update(
                    gaps=g,
                    alarm=alarm,
                    retry=retry,
                    total_ms=1000 * (time.perf_counter() - start),
                )
            else:
                y = call(ps, tag, 32, h, fn, l * b)
            row[policy] = {**y, "prime": prime}
        if i < 49:
            for c, y, g in zip(
                row["cold"]["ids"], row["watch"]["ids"], row["watch"]["gaps"]
            ):
                j = next((j for j, (u, v) in enumerate(zip(c, y)) if u != v), None)
                if j is not None:
                    budget = max(budget, g[j])
        report["batches"].append(row)
        tmp = Path(dest + ".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(dest)
        print("done", i, l, budget, flush=True)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
