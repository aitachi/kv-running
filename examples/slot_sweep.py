"""All M=1..2048 Marlin response multiplicities on first and last layers."""

import json
import sys
from collections import Counter
from pathlib import Path

from lt_awq import LLM, linears, torch, vllm
from row_pack import layout


@torch.inference_mode()
def sweep(mod, seed):
    gen = torch.Generator(device="cuda").manual_seed(seed)
    row = torch.randn(
        1, mod.input_size, generator=gen, device="cuda", dtype=torch.float16
    )

    def fingerprint(m):
        out = mod(row.expand(m, -1).contiguous())[0]
        weights = torch.arange(1, out.size(1) + 1, device="cuda", dtype=torch.long)
        weights = (weights**3) % 2147483647
        return torch.cat(
            [
                (part.contiguous().view(torch.int16).long() * weights).sum(1)
                for part in out.split(256)
            ]
        ).tolist()

    ref = fingerprint(2048)
    wanted = [ref[i] for i in layout(4, 512, 256, 256)]
    counts = Counter(wanted)
    classes = sorted(counts)
    supply = []
    for m in range(1, 2049):
        sig = fingerprint(m)
        if m == 2048:
            assert sig == ref
        bins = Counter(sig)
        supply.append([m, *[bins[c] for c in classes]])
    return {"seed": seed, "demand": [counts[c] for c in classes], "supply": supply}


def main(model, dest):
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=8256,
        max_num_seqs=4,
        max_num_batched_tokens=8192,
        block_size=64,
        num_gpu_blocks_override=134,
        gpu_memory_utilization=0.70,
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
    result = {
        "gpu": torch.cuda.get_device_name(),
        "version": vllm.__version__,
        "rows": {},
    }
    for i in [0, len(layers) - 1]:
        for j, (k, mod) in enumerate(linears(layers[i]).items()):
            rec = sweep(mod, 31407 + 10 * i + j)
            result["rows"][f"{i}/{k}"] = rec
            print(i, k, rec["demand"], flush=True)
            Path(dest).write_text(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
