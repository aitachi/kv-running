"""Full-vocabulary drift and two-stage projection matching. Run in isolation."""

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
from vllm import LLM, SamplingParams
from vllm.v1.sample.sampler import Sampler


def run(model, src, dest, mode):
    assert mode in ("std", "bi", "share", "cert")
    data = []
    for filename in src.split(","):
        with gzip.open(filename, "rt") as f:
            data.extend(json.load(f))
    assert len(data) == 60
    if mode in ("bi", "share", "cert"):
        data = data[30:]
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
        num_gpu_blocks_override=134 if mode == "share" else 144,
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
    compute = engine.compute_logits
    native = Sampler.greedy_sample
    trace = []

    def capture(h, *args, **kwargs):
        trace.append(h.clone())
        return compute(h, *args, **kwargs)

    scores = []

    def observe(z):
        scores.append(z.clone())
        return native(z)

    @torch.inference_mode()
    def build():
        plans = {}
        grid = {
            (len(x["ps"]) * x["l"], len(x["ps"]) * n)
            for x in data
            for n in (x["s"], x["l"] - x["s"] + 1)
        }
        if mode == "share":
            grid.update((len(x["ps"]) * x["l"], x["l"] - x["s"] + 1) for x in data)
            for x in data:
                b = len(x["ps"])
                grid.update(
                    (b * x["l"], n)
                    for n in range(x["s"] + (b - 1) * 64, b * x["s"], 64)
                )
        g = torch.Generator(device="cuda").manual_seed(903)
        for idx, group in enumerate(groups):
            for key, mod in group.items():
                cache = {}

                probe_x = torch.randn(
                    32,
                    mod.weight.shape[1],
                    generator=g,
                    dtype=torch.float16,
                    device="cuda",
                )

                def probe(n, mod=mod, cache=cache, probe_x=probe_x):
                    if n not in cache:
                        cache[n] = mod(
                            torch.nn.functional.pad(probe_x, (0, 0, 0, n - 32))
                        )[0][:32].clone()
                    return cache[n]

                for full, n in sorted(grid):
                    ref = probe(full)
                    candidates = sorted(
                        {
                            n,
                            full,
                            *[
                                min(full, n + i)
                                for i in (32, 64, 128, 256, 512, 1024, 2048, 4096)
                            ],
                            *[
                                i
                                for i in (1536, 2048, 3072, 4096, 6144)
                                if n < i < full
                            ],
                        }
                    )
                    for target in candidates:
                        if target == full or torch.equal(probe(target), ref):
                            break
                    plans.setdefault(f"{full}/{n}", {}).setdefault(key, []).append(
                        target
                    )
        return plans

    def call(ps, tag, n, hit, full, patch=False, record=False, watch=False):
        trace.clear()
        scores.clear()
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        t = time.perf_counter()
        undo = []
        count = len(ps) * (len(ps[0]) - hit)
        shared = mode == "share" and "common" in tag and hit > 0
        seen = []
        if shared and patch:
            for i, group in enumerate(groups):
                for key, mod in group.items():
                    undo.append((mod, mod.forward))

                    def dynamic(x, fn=mod.forward, i=i, key=key):
                        m = x.shape[0]
                        if m <= 4:
                            return fn(x)
                        q = plans.get(f"{full}/{m}")
                        target = q[key][i] if q else full
                        seen.append((m, target))
                        return fn(x) if m == target else padded(fn, m, target)(x)

                    mod.forward = dynamic
        elif patch:
            choices = plans[f"{full}/{count}"]
            for i, group in enumerate(groups):
                for key, mod in group.items():
                    target = choices[key][i]
                    if target != count:
                        undo.append((mod, mod.forward))
                        mod.forward = padded(mod.forward, count, target)
        gaps = []

        def monitor(z):
            y = native(z)
            top = z.topk(2, dim=1).values
            gaps.append(top[:, 0] - top[:, 1])
            return y

        if record:
            engine.compute_logits = capture
            Sampler.greedy_sample = staticmethod(observe)
        if watch:
            Sampler.greedy_sample = staticmethod(monitor)
        try:
            outputs = llm.generate(
                [
                    {
                        "prompt_token_ids": p,
                        "cache_salt": tag
                        if mode == "share" and "common" in tag
                        else tag + "-" + str(i),
                    }
                    for i, p in enumerate(ps)
                ],
                SamplingParams(
                    temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
                ),
                use_tqdm=False,
            )
            ids = [list(o.outputs[0].token_ids) for o in outputs]
            assert all(
                (o.num_cached_tokens >= hit if shared else o.num_cached_tokens == hit)
                and len(o.outputs[0].token_ids) == n
                for o in outputs
            )
            hits = [o.num_cached_tokens for o in outputs]
            if shared and patch:
                assert len(seen) == len(groups) * 4 and all(
                    v[0] == full - sum(hits) for v in seen
                ), (hits, seen[:2])
            gap = float(torch.stack(gaps).min()) if watch else None
        finally:
            for mod, f in undo:
                mod.forward = f
            if record:
                engine.compute_logits = compute
            if record or watch:
                Sampler.greedy_sample = staticmethod(native)
        torch.cuda.synchronize()
        out = {
            "ms": 1000 * (time.perf_counter() - t),
            "ids": ids,
            "peak": torch.cuda.max_memory_allocated() / 2**20,
            "hit": hit,
            "actual_hits": hits,
            "patches": sum(a != b for a, b in seen) if seen else len(undo),
            "gap": gap,
        }
        if record:
            h, z = torch.stack(trace), torch.stack(scores)
            assert z.argmax(-1).T.tolist() == ids and h.shape[:2] == z.shape[:2]
            return out, (h, z)
        return out

    def compare(ref, alt, ids, base):
        h, z = ref
        y, v = alt
        assert torch.isfinite(z).all() and torch.isfinite(v).all()
        e = y.float() - h.float()
        delta = z.double() - v.double()
        win = v.argmax(-1, keepdim=True)
        loss = delta.amax(-1) - delta.gather(-1, win).squeeze(-1)
        top = v.topk(2, dim=-1).values.double()
        margin = top[:, :, 0] - top[:, :, 1]
        table = (
            torch.stack(
                (e.norm(dim=-1), e.abs().amax(-1), margin, loss, delta.abs().amax(-1)),
                dim=-1,
            )
            .transpose(0, 1)
            .tolist()
        )
        return [
            row[: next((j + 1 for j, (a, b) in enumerate(zip(x, c)) if a != b), 32)]
            for row, x, c in zip(table, ids, base)
        ]

    for b in (1, 2, 4):
        call([[17] * 128] * b, f"warm{b}", 3, 0, 0)
    t = time.perf_counter()
    plans = build() if mode != "bi" else {}
    torch.cuda.synchronize()
    report = {
        "gpu": torch.cuda.get_device_name(),
        "version": vllm.__version__,
        "model": Path(model).name,
        "plans": plans,
        "setup_ms": 1000 * (time.perf_counter() - t),
        "mode": mode,
        "rows": [],
    }
    if mode == "cert":
        # Static norm cap via entrywise maximum, rounded up to the next power of two.
        import math

        wmax = float(head.weight.detach().abs().max())
        report["head"] = {
            "d": head.weight.shape[1],
            "vocab": head.weight.shape[0],
            "max": wmax,
            "cap": 2.0 ** math.ceil(math.log2(wmax)),
        }
    rng = random.Random(423)
    for i, x in enumerate(data):
        ps = x["ps"]
        full = len(ps) * x["l"]
        p = x["l"] - x["s"]
        row = {k: v for k, v in x.items() if k != "ps"}
        diag = i < 30 and mode == "std"
        tag = f"s{i}"

        def issue(k, rec=False, tag=tag, p=p, ps=ps, full=full):
            name = tag + k
            sharing = k in ("common", "common_fix")
            if sharing:
                assert len({tuple(a[:p]) for a in ps}) == 1
            hit = 0 if k == "cold" else p
            prime = (
                call(
                    [a[:p] + [100] for a in (ps[:1] if sharing else ps)],
                    name,
                    1,
                    0,
                    full,
                    k in ("both", "write", "gate", "common_fix"),
                )
                if hit
                else None
            )
            result = call(
                ps,
                name,
                32,
                hit,
                full,
                k in ("both", "read", "gate", "common_fix"),
                rec,
                k == "gate",
            )
            o = result[0] if rec else result
            o["prime"] = prime
            return result

        if mode == "cert":
            taps = []

            def tap(module, args, out, ps=ps, taps=taps):
                if out[0].shape[0] > 4:
                    taps.append(
                        torch.stack(
                            [
                                t.reshape(len(ps), -1, t.shape[-1])[:, -1].clone()
                                for t in out
                            ]
                        )
                    )

            handles = [layer.register_forward_hook(tap) for layer in layers]
            row["cold"], ref = issue("cold", True)
            cold = torch.stack(taps)
            taps.clear()
            row["both"], alt = issue("both", True)
            hot = torch.stack(taps[len(layers) :])
            for handle in handles:
                handle.remove()
            assert len(taps) == len(layers) * 2 and cold.shape == hot.shape
            row["both"]["path"] = compare(
                ref, alt, row["both"]["ids"], row["cold"]["ids"]
            )
            row["blocks"] = (cold.float() - hot.float()).abs().amax(-1).tolist()
            row["dtype"] = [str(ref[0].dtype), str(ref[1].dtype)]
            del ref, alt, hot, cold
        elif diag:
            row["cold"], ref = issue("cold", True)
            for k in ("hot", "both"):
                row[k], other = issue(k, True)
                row[k]["path"] = compare(ref, other, row[k]["ids"], row["cold"]["ids"])
                del other
            del ref
            if (
                row["cold"]["ids"] != row["hot"]["ids"]
                or row["both"]["ids"] != row["cold"]["ids"]
            ):
                for k in ("read", "write"):
                    row[k] = issue(k)
            if i == 29:
                report["radius"] = max(
                    t[3]
                    for r in report["rows"] + [row]
                    for lane in r["both"]["path"]
                    for t in lane
                )
        else:
            order = ["hot", "cold"] if mode == "bi" else ["hot", "cold", "both", "gate"]
            if mode == "share":
                order = ["hot", "common", "common_fix"]
            rng.shuffle(order)
            row["order"] = order
            for k in order:
                row[k] = issue(k)
                if k == "gate" and row[k]["gap"] <= report["radius"]:
                    row[k]["retry"] = call(ps, tag + "retry", 32, 0, full)
        report["rows"].append(row)
        tmp = Path(dest + ".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(dest)
        print(
            "done",
            i,
            [
                (k, sum(a != b for a, b in zip(row[k]["ids"], row["cold"]["ids"])))
                for k in row
                if "cold" in row and k in ("hot", "both", "write", "read")
            ],
            flush=True,
        )


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
