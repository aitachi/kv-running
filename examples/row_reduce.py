"""First-layer Marlin flag intervention with fixed weights, rows and activations."""

import json
import sys
from pathlib import Path

from lt_awq import LLM, linears, torch, vllm
from row_pack import layout
from vllm import _custom_ops as ops


@torch.inference_mode()
def measure(group, plans):
    raw = ops.marlin_gemm
    rng = torch.Generator(device="cuda").manual_seed(19377)
    results = []

    def compare(a, b):
        return [int((a != b).sum()), float((a.float() - b.float()).abs().max())]

    for b, l, w in [(4, 512, 256), (4, 2048, 320), (1, 8192, 256)]:
        full, n = b * l, b * w
        tag = f"{full}/{n}"
        idx = torch.tensor(layout(b, l, l - w, w), device="cuda")
        for key, mod in group.items():
            sample = torch.randn(
                full, mod.input_size, dtype=torch.float16, device="cuda", generator=rng
            )
            live = sample.index_select(0, idx)
            cfg = plans[tag][key]
            slots = torch.tensor(cfg["slots"], device="cuda")

            def run(x, ids, flag, mod=mod):
                calls = []

                def wrapper(*a, **kw):
                    calls.append(
                        [
                            kw["size_m"],
                            kw["size_n"],
                            kw["size_k"],
                            kw["use_fp32_reduce"],
                            kw["use_atomic_add"],
                        ]
                    )
                    kw["use_fp32_reduce"] = flag
                    return raw(*a, **kw)

                ops.marlin_gemm = wrapper
                try:
                    y = mod(x)[0]
                    assert (
                        len(calls) == 1
                        and calls[0][3:] == [True, False]
                        and calls[0][0] == x.size(0)
                    )
                    y = y if ids is None else y.index_select(0, ids)
                    assert torch.isfinite(y).all()
                    return y, calls[0]
                finally:
                    ops.marlin_gemm = raw

            out = {"shape": tag, "key": key, "packed": cfg["rows"]}
            cold = {}
            for flag in (True, False):
                ref, call = run(sample, idx, flag)
                cold[flag] = ref
                repeat, _ = run(sample, idx, flag)
                packed = live.new_zeros((cfg["rows"], live.size(1)))
                packed.index_copy_(0, slots, live)
                small, c1 = run(live, None, flag)
                alt, c2 = run(packed, slots, flag)
                out[str(flag)] = {
                    "repeat": compare(ref, repeat),
                    "native": compare(ref, small),
                    "pack": compare(ref, alt),
                    "calls": [call, c1, c2],
                }
                del repeat, packed, small, alt
            out["flag_change"] = compare(cold[True], cold[False])
            results.append(out)
            print(
                tag,
                key,
                out["flag_change"],
                out["True"]["native"],
                out["True"]["pack"],
                flush=True,
            )
            del cold, sample, live
    return results


def main(model, source, dest):
    plans = json.loads(Path(source).read_text())["plans"]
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
    rows = measure(linears(runner.get_model().model.layers[0]), plans)
    Path(dest).write_text(
        json.dumps(
            {
                "gpu": torch.cuda.get_device_name(),
                "version": vllm.__version__,
                "rows": rows,
            },
            allow_nan=False,
            indent=2,
        )
    )
    print("complete", len(rows), flush=True)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
