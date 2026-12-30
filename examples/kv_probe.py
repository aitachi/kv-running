"""Offline vLLM 0.28.0 / FlashAttention 2 causal probes. Never attach to a live server."""

from shape_large import (
    LLM,
    Path,
    SamplingParams,
    gzip,
    json,
    sys,
    torch,
    vllm,
    workload,
)
from vllm.v1.sample.sampler import Sampler

CASES = [(2, 512, 336, 1, 384), (8, 2048, 386, 5, 1856)]


def run(model, data_file, target):
    import random

    with gzip.open(data_file, "rt") as f:
        data = json.load(f)
    assert vllm.__version__ == "0.28.0"
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=8704,
        max_num_seqs=8,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=304,
        gpu_memory_utilization=0.85,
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
    runner = llm.llm_engine.engine_core.engine_core.model_executor.driver_worker.worker.model_runner
    layers = runner.kv_caches
    print(len(layers), layers[0].shape, flush=True)
    assert len(layers) == 28 and all(
        tuple(t.shape) == (304, 4, 64, 256) for t in layers
    )
    tables = runner.input_batch.block_table[0]
    native = Sampler.greedy_sample
    report = {
        "model": Path(model).name,
        "engine": vllm.__version__,
        "device": torch.cuda.get_device_name(),
        "cases": [],
    }
    saved = []
    state = {}

    def sample(logits):
        best = native(logits)
        if not state:
            return best
        if not state["tokens"]:
            blocks = state["pages"]
            allids = tables.get_cpu_tensor()[: state["b"], :blocks].clone().long()
            assert (
                allids.min() > 0
                and allids.max() < 304
                and allids.unique().numel() == allids.numel()
            ), allids
            cpu = allids[state["lane"]]
            state["ids"] = cpu.tolist()
            ids = cpu.to(logits.device)
            action = state["action"]
            stats = []
            for j, t in enumerate(layers):
                actual = t.index_select(0, ids)
                if action == "capture":
                    saved.append(actual)
                    continue
                ref = saved[j][:blocks]
                if action in ("prime", "all", "low", "high", "key", "value", "sham"):
                    if (
                        action == "all"
                        or action == "prime"
                        or (action == "low" and j < 14)
                        or (action == "high" and j >= 14)
                    ):
                        actual.copy_(ref)
                    elif action == "key":
                        actual[..., :128].copy_(ref[..., :128])
                    elif action == "value":
                        actual[..., 128:].copy_(ref[..., 128:])
                    t.index_copy_(0, ids, actual)
                if action != "prime":
                    delta = (actual.float() - ref.float()).abs()
                    prefix = state["prefix"] // 64
                    stats.append(
                        torch.stack(
                            [
                                op(z)
                                for region in (delta[:prefix], delta[prefix:])
                                for z in region.split(128, dim=-1)
                                for op in (
                                    torch.amax,
                                    lambda x: (x != 0).float().mean(),
                                )
                            ]
                        )
                    )
            state["stats"] = torch.stack(stats).cpu().tolist() if stats else []
        state["tokens"].append(best.clone())
        state["scores"].append(logits[state["lane"]].detach().clone().float())
        return best

    def issue(ps, tag, n, hit=0, action=None, lane=0, prefix=0):
        state.clear()
        if action:
            state.update(
                b=len(ps),
                pages=len(ps[0]) // 64,
                lane=lane,
                prefix=prefix,
                action=action,
                tokens=[],
                scores=[],
            )
        a = llm.generate(
            [
                {"prompt_token_ids": p, "cache_salt": f"{tag}-{i}"}
                for i, p in enumerate(ps)
            ],
            SamplingParams(
                temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
            ),
            use_tqdm=False,
        )
        assert [x.num_cached_tokens for x in a] == [hit] * len(ps)
        if not action:
            return None
        ids = [list(x.outputs[0].token_ids) for x in a]
        assert torch.stack(state["tokens"]).T.tolist() == ids
        return ids, torch.stack(state["scores"]), state["stats"], state["ids"]

    Sampler.greedy_sample = staticmethod(sample)
    try:
        for b in [1, 2, 4, 8]:
            issue([[17] * 128] * b, f"warm{b}", 4)
        for b, l, start, lane, prefix in CASES:
            saved.clear()
            batch, keys = workload(data, b, l, start)
            ps = batch[0]
            ref, z, _, _ = issue(ps, f"cold{start}", 32, 0, "capture", lane, prefix)
            case = {
                "b": b, "l": l, "keys": keys[:b], "lane": lane, "prefix": prefix, "cold": ref, "trials": []
            }
            report["cases"].append(case)
            for rep in range(2):
                arms = [
                    "repeat",
                    "hot",
                    "sham",
                    "prime",
                    "all",
                    "low",
                    "high",
                    "key",
                    "value",
                    "short",
                    "near",
                ]
                random.Random(start + rep).shuffle(arms)
                for arm in arms:
                    tag = f"{start}-{rep}-{arm}"
                    h = {"repeat": 0, "short": 64, "near": l - 64}.get(arm, prefix)
                    if h:
                        prior = issue(
                            [p[:h] + [100] for p in ps],
                            tag,
                            1,
                            0,
                            "prime" if arm == "prime" else None,
                            lane,
                            h,
                        )
                    ids, y, stats, blocks = issue(
                        ps, tag, 32, h, arm if arm != "prime" else "hot", lane, prefix
                    )
                    if arm == "prime":
                        assert blocks[: h // 64] == prior[3]
                    a = ref[lane]
                    d = ids[lane]
                    t = next((i + 1 for i, (x, v) in enumerate(zip(a, d)) if x != v), 0)
                    upto = t or len(a)
                    r = z[:upto]
                    s = y[:upto]
                    assert (
                        r.argmax(-1).tolist() == a[:upto]
                        and s.argmax(-1).tolist() == d[:upto]
                    )
                    delta = s - r

                    def margin(scores):
                        top = scores.topk(2, dim=-1).values
                        return top[:, 0] - top[:, 1]

                    diff = (
                        s.gather(1, r.argmax(-1, keepdim=True)).squeeze(1)
                        - s.max(-1).values
                    )
                    m = (
                        torch.stack(
                            (
                                margin(r),
                                margin(s),
                                delta.abs().amax(-1),
                                delta.amax(-1) - delta.amin(-1),
                                diff,
                            ),
                            1,
                        )
                        .cpu()
                        .tolist()
                    )
                    row = {
                        "arm": arm, "rep": rep, "hit": h, "ids": ids, "first": t, "layer": stats, "step": m
                    }
                    if t:
                        i, j = a[t - 1], d[t - 1]
                        row["pair"] = [
                            i,
                            j,
                            float(r[-1, i]),
                            float(r[-1, j]),
                            float(s[-1, i]),
                            float(s[-1, j]),
                        ]
                    case["trials"].append(row)
                    print("probe", b, rep, arm, t, m[-1], flush=True)
                    tmp = Path(target + ".tmp")
                    tmp.write_text(json.dumps(report, allow_nan=False))
                    tmp.replace(target)
    finally:
        Sampler.greedy_sample = staticmethod(native)


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
