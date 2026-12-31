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
    offload = 0.0 if mode == "bi" else float(mode)
    study = os.getenv("KV_ROWS")
    wide = os.getenv("KV_LANES") == "all"
    lanes = wide or os.getenv("KV_LANES") == "1"
    with gzip.open(src, "rt") as f:
        data = json.load(f)
    guarded = study.startswith("guard")
    repeat = guarded or study in (
        "turns",
        "service",
        "cross",
        "repair",
        "repair2",
        "timeline",
        "screen",
        "live",
    )
    fresh = repeat or study in ("fresh", "clients")
    assert (guarded and len(data) in (112, 56, 40)) or len(data) == (
        56 if repeat else 35 if fresh else 30
    )
    if study:
        from row_pack import indexed, layout, prepare

        assert fresh or study in ("pilot", "all", "case")
        keep = (
            range(len(data))
            if fresh
            else {"pilot": (2, 5, 9, 10, 19, 20), "case": (23,), "all": range(30)}[
                study
            ]
        )
        data = [x for i, x in enumerate(data) if i in keep]
        lanes = True
    long = 8192
    reduced = (
        study in ("guarddirection", "guardcomponent")
        and os.getenv("DIR_REDUCED") == "1"
    )
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=384
        if study in ("guardfit", "guardshort")
        else 8192
        if "SmolLM2" in model and guarded
        else long + 64,
        max_num_seqs=4,
        max_num_batched_tokens=4096 if reduced else 8192,
        block_size=64,
        num_gpu_blocks_override=26
        if study == "guardfit"
        else int(os.getenv("DISPATCH_POOL", "134"))
        if study in ("guardshort", "guardqueue")
        else 134,
        cpu_offload_gb=offload,
        gpu_memory_utilization=0.85 if "32B" in model else 0.70,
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
        g = torch.Generator(device="cuda").manual_seed(903)
        for idx, group in enumerate(groups[:1]):
            for key, mod in group.items():
                cache = {}

                probe_x = torch.randn(
                    32,
                    mod.input_size,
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
                    plans.setdefault(f"{full}/{n}", {}).setdefault(key, []).extend(
                        [target] * len(groups)
                    )
        return plans

    def call(ps, tag, n, hit, full, patch=False, record=False, watch=False):
        trace.clear()
        scores.clear()
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        t = time.perf_counter()
        undo = []
        visits = []
        count = len(ps) * (len(ps[0]) - hit)
        if patch:
            tag_shape = f"{full}/{count}"
            if study in ("guardcomponent", "guardshort"):
                choices = {}
                if isinstance(patch, tuple):
                    slot_ids = torch.tensor(
                        layout(len(ps), full // len(ps), hit, count // len(ps)),
                        device="cuda",
                    )
            else:
                choices = plans[tag_shape]
            if patch == "shift":
                b = len(ps)
                slots = torch.tensor(
                    [(i + 1) % full for i in layout(b, full // b, hit, count // b)],
                    device="cuda",
                )
            for i, group in enumerate(groups):
                for key, mod in group.items():
                    if isinstance(patch, dict) and (
                        key not in patch["keys"] or not patch["lo"] <= i < patch["hi"]
                    ):
                        continue
                    if isinstance(patch, tuple):
                        component, lo, hi = patch
                        if key != "qkv" or not lo <= i < hi:
                            continue
                        if study in ("guardcomponent", "guardshort"):
                            target, slots, direct = full, slot_ids, False
                        else:
                            target, slots, direct = maps[tag_shape, key]
                        if direct:
                            continue
                        from guard_diag import mixed

                        undo.append((mod, mod.forward))
                        mod.forward = mixed(
                            mod.forward,
                            indexed(mod.forward, count, target, slots),
                            layers[i].self_attn,
                            count,
                            component,
                            visits if study == "guardcomponent" else None,
                        )
                        continue
                    if patch in ("pack", "shift"):
                        if patch == "pack":
                            target, slots, direct = maps[tag_shape, key]
                            if direct:
                                continue
                        else:
                            target = full
                        undo.append((mod, mod.forward))
                        mod.forward = indexed(mod.forward, count, target, slots)
                        continue
                    target = full if lanes else choices[key][i]
                    if target != count:
                        undo.append((mod, mod.forward))
                        if patch == "lanes" or isinstance(patch, dict):

                            def placed(x, fn=mod.forward):
                                if x.shape[0] != count:
                                    return fn(x)
                                if study in ("guardcomponent", "guardshort"):
                                    visits.append("lanes")
                                b = len(ps)
                                length = full // b
                                real = count // b
                                offset = hit
                                if reduced and length > 4096:
                                    assert b == 1 and real <= 4096
                                    length = 4096
                                    offset = length - real
                                if isinstance(patch, dict) and patch.get("extra"):
                                    offset = patch["extra"]
                                    length = real + offset
                                wide = torch.nn.functional.pad(
                                    x.reshape(b, real, -1),
                                    (0, 0, offset, length - real - offset),
                                )
                                y, bias = fn(wide.flatten(0, 1))
                                return y.reshape(b, length, -1)[
                                    :, offset : offset + real
                                ].reshape(count, -1).contiguous(), bias

                            mod.forward = placed
                        else:
                            mod.forward = padded(mod.forward, count, target)
        gaps = []
        features = []
        early = isinstance(watch, (tuple, dict))
        marker = engine.lm_head.org_vocab_size - 1 if early else None
        if early:
            limit = watch["limit"] if isinstance(watch, dict) else 0.0
            mask = torch.tensor(
                watch.get("mask", (True,) * len(ps))
                if isinstance(watch, dict)
                else watch,
                dtype=torch.bool,
                device="cuda",
            )
            assert len(mask) == len(ps)
            fired = []

        def monitor(z):
            y = native(z)
            if watch == "dir":
                if record:
                    scores.append(z.clone())
                top, indices = z.topk(3, dim=1)
                diff = (
                    head.weight[indices[:, 0]].float()
                    - head.weight[indices[:, 1]].float()
                )
                features.append(
                    torch.stack(
                        (
                            top[:, 0] - top[:, 1],
                            top[:, 0] - top[:, 2],
                            diff.norm(dim=1),
                        ),
                        1,
                    )
                )
            else:
                top = z.topk(2, dim=1).values
            gaps.append(top[:, 0] - top[:, 1])
            if early:
                signal = ((gaps[-1] <= limit) & mask).any()
                fired.append(signal)
                y = torch.where(signal, marker, y)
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
                        "cache_salt": tag + "-" + str(i),
                    }
                    for i, p in enumerate(ps)
                ],
                SamplingParams(
                    temperature=0,
                    max_tokens=n,
                    ignore_eos=True,
                    detokenize=False,
                    stop_token_ids=[marker] if early else None,
                ),
                use_tqdm=False,
            )
            ids = [list(o.outputs[0].token_ids) for o in outputs]
            hits = [o.num_cached_tokens for o in outputs]
            halted = early and bool(fired[-1])
            assert all(t == hit for t in hits), (tag, hit, hits)
            if halted:
                assert all(len(q) == len(fired) and q[-1] == marker for q in ids)
                ids = [q[:-1] for q in ids]
            else:
                assert all(len(q) == n for q in ids)
            if early:
                assert all(marker not in q for q in ids)

            if reduced and len(ps) == 1 and not early:
                # A long single request can have discarded samples at prefill chunk boundaries.
                # The returned tokens must agree with the retained 32 sample logits below.
                for log in (trace, scores, gaps, features):
                    if log:
                        assert len(log) >= n
                        del log[:-n]
            gap = float(torch.stack(gaps).min()) if watch else None
            if features:
                vec = torch.stack(features).transpose(0, 1).tolist()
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
            "patches": len(undo),
            "gap": gap,
        }
        if features:
            out["features"] = vec
        if study in ("guardcomponent", "guardshort"):
            out["visits"] = len(visits)
        if watch == "rows":
            out["row_gaps"] = torch.stack(gaps).T.tolist()
        if early:
            out.update(halted=halted, steps=len(fired))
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
    if guarded and (
        "AWQ" not in model
        or study in ("guarddirection", "guardqueue", "guardshort", "guardcomponent")
    ):
        plans, maps = {}, {}
    elif study:
        with torch.inference_mode():
            plans, maps = prepare(groups, data)
    else:
        plans = build()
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
    if study:
        report.update(
            study=study,
            torch=str(torch.__version__),
            cuda=torch.version.cuda,
            seed=3761,
        )
    if fresh:
        import hashlib

        report["input_sha256"] = hashlib.sha256(json.dumps(data).encode()).hexdigest()
        if reduced:
            report["token_budget"] = 4096
        if guarded:
            from guard_run import execute

            execute(
                study, data, call, compare, report, dest, layers, engine.lm_head, runner
            )
            return
        if study in ("cross", "repair", "repair2", "screen", "timeline", "live"):
            from probe_run import execute as run_probe

            run_probe(study, data, call, compare, report, dest, layers)
            return
        if repeat:
            from turn_run import execute

            execute(study, data, call, compare, report, dest)
            return
        if study == "clients":
            from slot_clients import replay

            replay(data, call, report, dest)
            return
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
    rng = random.Random(166)
    report["offload_gib"] = offload
    report["layers"] = len(groups)
    report["quantization"] = str(llm.llm_engine.vllm_config.model_config.quantization)
    for i, x in enumerate(data):
        if not study and lanes and not wide and i not in (2, 5, 9, 10, 19, 20):
            continue
        ps = x["ps"]
        full = len(ps) * x["l"]
        p = x["l"] - x["s"]
        row = {k: v for k, v in x.items() if k != "ps"}
        order = ["cold", "compact", "lanes"] if lanes else ["hot", "cold", "both"]
        if wide:
            order.append("hot")
        if study:
            order = ["cold", "hot", "lanes", "pack"]
            if study != "all" and not fresh:
                order += ["shift", "compact"]
        rng.shuffle(order)
        row["order"] = order
        captures = {}
        for k in order:
            tag = f"awq{i}-{k}"
            hit = p if k != "cold" else 0
            prime = (
                call(
                    [a[:p] + [100] for a in ps],
                    tag,
                    1,
                    0,
                    full,
                    k
                    if lanes and k in ("compact", "lanes", "pack", "shift")
                    else k == "both",
                )
                if hit
                else None
            )
            row[k], tensors = call(
                ps,
                tag,
                32,
                hit,
                full,
                k
                if lanes and k in ("compact", "lanes", "pack", "shift")
                else k == "both",
                True,
            )
            captures[k] = tuple(t.cpu() for t in tensors)
            del tensors
            trace.clear()
            scores.clear()
            row[k]["prime"] = prime
        for k in order:
            if k == "cold":
                continue
            row[k]["path"] = compare(
                captures["cold"], captures[k], row[k]["ids"], row["cold"]["ids"]
            )
        captures.clear()
        report["rows"].append(row)
        tmp = Path(dest + ".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(dest)
        print(
            "done",
            i,
            [
                sum(a != b for a, b in zip(row[k]["ids"], row["cold"]["ids"]))
                for k in order
                if k != "cold"
            ],
            flush=True,
        )


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
