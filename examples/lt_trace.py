"""AWQ first-two-layer boundary audit, retaining every comparable row."""

import gzip
import json
import sys
from pathlib import Path

from lt_awq import LLM, SamplingParams, torch, vllm


def run(model, src, dest):
    data = json.loads(gzip.decompress(Path(src).read_bytes()))
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=8256,
        max_num_seqs=4,
        max_num_batched_tokens=8192,
        block_size=64,
        num_gpu_blocks_override=134,
        cpu_offload_gb=0,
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
    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "rows": [],
    }
    ref = {}
    hooks = []

    def compare(name, x):
        if x.ndim != 2 or x.shape[0] <= 4:
            return
        width = {"cold": l, "write": h + 1, "read": s}[phase]
        assert x.shape[0] == 4 * width and name not in row[phase]
        y = x.reshape(4, width, -1)
        if phase == "cold":
            ref[name] = y.clone()
            row[phase][name] = list(y.shape)
        else:
            a, b = (
                (ref[name][:, :h], y[:, :h])
                if phase == "write"
                else (ref[name][:, h:], y)
            )
            # Compute per lane to limit transient memory.
            errors = []
            for u, v in zip(a, b, strict=True):
                diff = (u.float() - v.float()).abs()
                errors.append(
                    [
                        int(diff.count_nonzero()),
                        float(diff.max()),
                        int(diff[-1].count_nonzero()),
                    ]
                )
            row[phase][name] = errors

    def hook_for(tag):
        def observe(mod, args, out):
            if tag.endswith(".o"):
                compare(tag[:-1] + "attention", args[0])
            compare(tag, out[0] if isinstance(out, tuple) else out)
            if isinstance(out, tuple) and len(out) > 1 and torch.is_tensor(out[1]):
                compare(tag + "_aux", out[1])

        return observe

    for j, layer in enumerate(layers[:2]):
        for key, mod in [
            ("norm", layer.input_layernorm),
            ("qkv", layer.self_attn.qkv_proj),
            ("o", layer.self_attn.o_proj),
            ("post", layer.post_attention_layernorm),
            ("up", layer.mlp.gate_up_proj),
            ("act", layer.mlp.act_fn),
            ("down", layer.mlp.down_proj),
        ]:
            hooks.append(mod.register_forward_hook(hook_for(f"{j}.{key}")))
    try:
        for i in (2, 5, 9, 10, 19, 20):
            x = data[i]
            l, s = x["l"], x["s"]
            h = l - s
            row = {"idx": i, "keys": x["keys"], "ids": {}}
            for phase in ("cold", "write", "read"):
                ps = x["ps"] if phase != "write" else [p[:h] + [100] for p in x["ps"]]
                row[phase] = {}
                salt = f"trace{i}-{phase == 'cold'}-"
                outputs = llm.generate(
                    [
                        {"prompt_token_ids": p, "cache_salt": salt + str(a)}
                        for a, p in enumerate(ps)
                    ],
                    SamplingParams(
                        temperature=0, max_tokens=1, ignore_eos=True, detokenize=False
                    ),
                    use_tqdm=False,
                )
                assert all(
                    o.num_cached_tokens == (h if phase == "read" else 0)
                    for o in outputs
                )
                row["ids"][phase] = [o.outputs[0].token_ids[0] for o in outputs]
                assert list(row[phase]) == list(row["cold"]) and len(row[phase]) >= 16
            ref.clear()
            report["rows"].append(row)
            Path(dest).write_text(json.dumps(report, allow_nan=False))
            print(
                "done",
                i,
                [
                    next((k for k, v in row[a].items() if any(t[0] for t in v)), None)
                    for a in ("write", "read")
                ],
                flush=True,
            )
    finally:
        for hook in hooks:
            hook.remove()


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
