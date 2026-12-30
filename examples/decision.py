"""Candidate checks with optional projection interventions. Run in isolation."""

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
from decision_math import verify
from kv_adaptive import linears, padded, profile
from vllm import LLM, SamplingParams
from vllm.v1.sample.sampler import Sampler


def run(model, src, dest, mode):
    assert mode in ("std", "bi", "legacy", "react")
    tau = 3 / 64 if "7B" in model else 1 / 64
    with gzip.open(src, "rt") as f:
        data = json.load(f)
    if mode == "legacy":
        tails = data["tails"]
        docs = []
        start = 0
        for i, (b, l, s) in enumerate(data["grid"]):
            rows = tails[start : start + b]
            start += b
            if i >= 49:
                docs.append(
                    {
                        "l": l,
                        "s": s,
                        "domain": "legacy",
                        "keys": [key for key, t in rows],
                        "ps": [data["base"][: l - len(t)] + t for key, t in rows],
                    }
                )
        data = docs
    long = 4096 if mode == "legacy" else 8192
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

    engine = runner.get_model()
    head = engine.lm_head
    assert head.weight.dtype == torch.float16 and getattr(head, "bias", None) is None
    native = Sampler.greedy_sample
    compute = engine.compute_logits
    state = {}

    def capture(hidden_states, *args, **kwargs):
        state["hidden"] = hidden_states
        return compute(hidden_states, *args, **kwargs)

    def sample(scores):
        first = native(scores)
        z, ids = scores.topk(3, dim=1)
        gap = z[:, 0] - z[:, 1]
        ev = []
        if state["local"] and not state.get("halt"):
            h = state["hidden"]
            assert h.shape[0] == len(first)
            active = ((gap <= tau) & (z[:, 1] > z[:, 2])).nonzero().flatten().tolist()
            if active:
                first = first.clone()
            for i in active:
                a = int(first[i])
                b = int(ids[i, 0]) if int(ids[i, 0]) != a else int(ids[i, 1])
                sign, level, val, bound = verify(h[i], head.weight[a], head.weight[b])
                new = b if sign < 0 or (sign == 0 and b < a) else a
                if mode != "react":
                    first[i] = new
                elif new != a:
                    state["halt"] = True
                ev.append([i, a, b, level, val, bound, new])
        state["steps"].append((first.clone(), gap, (z[:, 1] == z[:, 2]), ev))
        return first

    def call(ps, tag, n, hit, arm):
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        t = time.perf_counter()
        undo = []
        monitor = arm in ("watch", "local", "combined")
        if monitor:
            state.clear()
            state.update(steps=[], local=arm != "watch")
            if state["local"] and not state.get("halt"):
                engine.compute_logits = capture
            Sampler.greedy_sample = staticmethod(sample)
        if arm in ("early", "late", "combined"):
            count = len(ps) * (len(ps[0]) - hit)
            for group in groups[:2] if arm == "early" else groups[-2:]:
                for key, mod in group.items():
                    target = plans[f"{len(ps) * len(ps[0])}/{count}"][key]["chosen"]
                    if count != target:
                        undo.append((mod, mod.forward))
                        mod.forward = padded(mod.forward, count, target)
        try:
            outputs = llm.generate(
                [
                    {"prompt_token_ids": p, "cache_salt": tag + "-" + str(i)}
                    for i, p in enumerate(ps)
                ],
                SamplingParams(
                    temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
                ),
                use_tqdm=False,
            )
            y = [list(o.outputs[0].token_ids) for o in outputs]
            assert all(
                o.num_cached_tokens == hit and len(o.outputs[0].token_ids) == n
                for o in outputs
            )
            extra = {}
            if monitor:
                actual, gaps, multi = [
                    torch.stack([step[j] for step in state["steps"]]).T.tolist()
                    for j in range(3)
                ]
                assert actual == y
                extra = {
                    "gaps": gaps,
                    "multi": multi,
                    "events": [
                        [j] + e for j, x in enumerate(state["steps"]) for e in x[3]
                    ],
                }
        finally:
            for mod, f in undo:
                mod.forward = f
            if monitor:
                engine.compute_logits = compute
                Sampler.greedy_sample = staticmethod(native)
                state.clear()
        torch.cuda.synchronize()
        return {
            "ids": y,
            "hit": hit,
            "ms": 1000 * (time.perf_counter() - t),
            "peak": torch.cuda.max_memory_allocated() / 2**20,
            "patched": len(undo),
            **extra,
        }

    for b in (1, 2, 4):
        call([[17] * 128] * b, f"warm{b}", 3, 0, "hot")
    t = time.perf_counter()
    plans = (
        {}
        if mode not in ("std", "react")
        else profile(
            layers[0],
            sorted(
                {
                    (len(x["keys"]), x["l"], 64 if mode == "react" else x["s"], 0)
                    for x in data
                }
            ),
        )
    )
    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "mode": mode,
        "tau": tau,
        "setup": 1000 * (time.perf_counter() - t),
        "plans": plans,
        "rows": [],
    }
    rng = random.Random(12031)
    for i, x in enumerate(data):
        ps = x["ps"]
        order = (
            ["hot", "cold"]
            if mode != "std"
            else ["cold", "hot", "watch", "local", "early", "late", "combined"]
        )
        if mode in ("legacy", "react"):
            order = ["local", "hot"]
        rng.shuffle(order)
        row = {k: v for k, v in x.items() if k != "ps"}
        row["order"] = order
        for arm in order:
            tag = f"dec{i}-{arm}"
            h = 0 if arm == "cold" else x["l"] - x["s"]
            prime = (
                call([p[:h] + [100] for p in ps], tag, 1, 0, "hot")["ms"] if h else 0.0
            )
            out = call(ps, tag, 32, h, arm)
            out["prime"] = prime
            if arm == "watch" and min(map(min, out["gaps"])) <= tau:
                out["retry"] = call(ps, tag + "-r", 32, 0, "cold")
            if mode == "react" and arm == "local":
                changes = [e for e in out["events"] if e[2] != e[-1]]
                if changes:
                    replay = call(ps, tag, 32, x["l"] - 64, "late")
                    out["replay"] = replay
                    for j, lane, _, _, _, _, _, new in changes:
                        proposal = replay["ids"][lane]
                        orig = out["ids"][lane]
                        if orig[:j] == proposal[:j] and proposal[j] == new:
                            out["ids"][lane] = proposal
            row[arm] = out
        report["rows"].append(row)
        tmp = Path(dest + ".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(dest)
        print("done", i, row["domain"], row["l"], flush=True)


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
