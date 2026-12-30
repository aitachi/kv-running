"""Select cuBLASLt algorithms on real row counts and compare with padding. Run in isolation."""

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
from kv_adaptive import linears, padded
from lt_rows import Search
from vllm import LLM, SamplingParams


def run(model, src, dest, mode):
    archive = json.loads(Path(mode).read_text())
    data = []
    for filename in src.split(","):
        with gzip.open(filename, "rt") as f:
            data.extend(json.load(f))
    assert len(data) == (179 if os.getenv("KV_RUN") == "rank" else 60)

    long = 8192
    if "smollm" in model.lower() and long == 8192:
        long = 8128
        for x in data:
            if x["l"] == 8192:
                x["l"] = long
                x["ps"] = [p[:64] + p[128:] for p in x["ps"]]
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=long + 64,
        max_num_seqs=4,
        max_num_batched_tokens=8192,
        block_size=64,
        num_gpu_blocks_override=144,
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

    ctx = Search()
    dynamic = os.getenv("KV_RUN") in ("http", "verify", "rank")

    @torch.inference_mode()
    def profile():
        plans = {}
        rng = torch.Generator(device="cuda").manual_seed(445)
        for shape, ops in archive["plans"].items():
            full, n = map(int, shape.split("/"))
            plans[shape] = {}
            for key, targets in ops.items():
                assert len(set(targets)) == 1
                if targets[0] == n:
                    continue
                m = groups[0][key]
                plan = ctx.plan(n, m.weight, m.bias)
                if not getattr(plan, "extended", False):
                    plan.extend(ctx.plan(full, m.weight, m.bias))
                    plan.extended = True
                candidates = list(plan.valid)
                for group in (groups[0], groups[len(groups) // 2], groups[-1]):
                    if not candidates:
                        break
                    mod = group[key]
                    assert not mod.skip_bias_add
                    x = torch.randn(
                        (full, mod.weight.shape[1]),
                        dtype=torch.float16,
                        device="cuda",
                        generator=rng,
                    )
                    ref = mod(x)[0][:n].clone()
                    keep = []
                    for slot in candidates:
                        out = plan.launch(x[:n], mod.weight, mod.bias, slot)
                        if torch.equal(out, ref):
                            keep.append(slot)
                    candidates = keep
                j = candidates[0] if candidates else None
                plans[shape][key] = {
                    "slot": j,
                    "matches": len(candidates),
                    "count": len(plan.valid),
                    "pad": targets[0],
                    "algorithm": list(plan.options[j].algo) if j is not None else None,
                }
        return plans

    def issue(ps, tag, hit, full, kind, steps):
        n = len(ps) * (len(ps[0]) - hit)
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        start = time.perf_counter()
        bytes_used = 0
        if dynamic:
            if kind not in ("hot", "pad"):
                for key, spec in plans[f"{full}/{n}"].items():
                    if spec["slot"] is not None:
                        mod = groups[0][key]
                        pl = ctx.plan(n, mod.weight, mod.bias)
                        bytes_used = max(bytes_used, pl.options[spec["slot"]].workspace)
            ctx.scratch = torch.empty(bytes_used, device="cuda", dtype=torch.uint8)
        undo = []
        uses = padrows = 0
        if kind != "hot":
            for key, spec in plans[f"{full}/{n}"].items():
                for group in groups:
                    m = group[key]
                    if spec["slot"] is not None and kind != "pad":
                        undo.append((m, m.forward))
                        plan = ctx.plan(n, m.weight, m.bias)

                        def forward(x, fn=m.forward, mod=m, p=plan, i=spec["slot"]):
                            if x.shape[0] != n:
                                return fn(x)
                            return p.launch(x, mod.weight, mod.bias, i), None

                        m.forward = forward
                        uses += 1
                    elif kind != "bare":
                        undo.append((m, m.forward))
                        m.forward = padded(m.forward, n, spec["pad"])
                        padrows += spec["pad"] - n
        try:
            outputs = llm.generate(
                [
                    {"prompt_token_ids": a, "cache_salt": tag + "-" + str(i)}
                    for i, a in enumerate(ps)
                ],
                SamplingParams(
                    temperature=0, max_tokens=steps, ignore_eos=True, detokenize=False
                ),
                use_tqdm=False,
            )
            ids = [list(o.outputs[0].token_ids) for o in outputs]
            assert all(
                o.num_cached_tokens == hit and len(o.outputs[0].token_ids) == steps
                for o in outputs
            )
        finally:
            if dynamic:
                ctx.scratch = None
            for m, fn in undo:
                m.forward = fn
        torch.cuda.synchronize()
        return {
            "ms": (time.perf_counter() - start) * 1000,
            "peak": torch.cuda.max_memory_allocated() / 2**20,
            "hit": hit,
            "ids": ids,
            "workspace": bytes_used if dynamic else 8388608,
            "lt": uses,
            "padrows": padrows,
        }

    plans = {}
    for b in [1, 2, 4]:
        issue([[17] * 128] * b, f"warm{b}", 0, 0, "hot", 3)
    start = time.perf_counter()
    if dynamic:
        ctx.scratch = torch.empty(8388608, device="cuda", dtype=torch.uint8)
    plans = profile()
    torch.cuda.synchronize()
    report = {
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "model": Path(model).name,
        "search_ms": (time.perf_counter() - start) * 1000,
        "plans": plans,
        "rows": [],
    }
    if dynamic:
        from lt_trial import trial

        try:
            trial(data, archive, report, issue, dest, runner.get_model())
        finally:
            ctx.close()
        return
    rng = random.Random(943)
    for idx, (r, old) in enumerate(zip(data, archive["rows"], strict=True)):
        assert r["keys"] == old["keys"] and r["l"] == old["l"]
        ps = r["ps"]
        h = r["l"] - r["s"]
        full = len(ps) * r["l"]
        row = {k: v for k, v in r.items() if k != "ps"}
        order = ["bare"]
        if idx >= 30:
            order += ["hot", "pad"]
        if any(
            p["slot"] is None
            for count in (len(ps) * r["s"], len(ps) * (h + 1))
            for p in plans[f"{full}/{count}"].values()
        ):
            order.append("hybrid")
        rng.shuffle(order)
        row["order"] = order
        for kind in order:
            tag = f"lt{idx}-{kind}"
            prime = issue([a[:h] + [100] for a in ps], tag, 0, full, kind, 1)
            out = issue(ps, tag, h, full, kind, 32)
            out["prime"] = prime
            row[kind] = out
        report["rows"].append(row)
        tmp = Path(dest + ".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(dest)
        print(
            "done",
            idx,
            {
                k: sum(a != b for a, b in zip(row[k]["ids"], old["cold"]["ids"]))
                for k in order
            },
            flush=True,
        )
    ctx.close()


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
