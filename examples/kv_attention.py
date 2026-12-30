"""Isolated FA2 prefill controls. Never changes K/V storage or the live scheduler."""

import copy

from kv_probe import CASES
from shape_large import (
    LLM,
    Path,
    SamplingParams,
    gzip,
    json,
    random,
    sys,
    torch,
    vllm,
    workload,
)
from vllm.v1.attention.backends.flash_attn import FlashAttentionImpl


def run(model, src, out):
    with gzip.open(src, "rt") as f:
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
    native = FlashAttentionImpl.forward
    state = {}
    saved = []
    report = {"version": vllm.__version__, "model": Path(model).name, "cases": []}

    def trace(
        self, layer, query, key, value, kv_cache, attn_metadata, output, *args, **kwargs
    ):
        md = attn_metadata

        def apply(q, m, o):
            return native(self, layer, q, key, value, kv_cache, m, o, *args, **kwargs)

        if not state or md is None or md.max_query_len <= 1:
            return apply(query, md, output)
        b, l, p, lane, arm = state["spec"]
        size = l if arm == "cold" else l - p
        suffix = l - p
        j = len(state["rows"])
        assert (
            md.num_actual_tokens == b * size
            and md.max_query_len == size
            and md.max_seq_len == l
        )
        assert (
            not md.use_cascade
            and md.scheduler_metadata is None
            and self.vllm_flash_attn_version == 2
        )
        assert md.query_start_loc.tolist() == [i * size for i in range(b + 1)]
        stop = (lane + 1) * size
        sl = slice(stop - suffix, stop)
        q = query[sl]
        if arm in ("extra64", "extra128", "fullwidth"):
            extra = p if arm == "fullwidth" else (64 if arm == "extra64" else 128)
            width = size + extra
            assert width <= l
            tmp = copy.copy(md)
            tmp.num_actual_tokens = b * width
            tmp.max_query_len = width
            tmp.query_start_loc = md.query_start_loc // size * width
            padded = query.new_zeros((b, width, *query.shape[1:]))
            padded[:, extra:].copy_(query[: b * size].view(b, size, *query.shape[1:]))
            buf = output.new_empty((b * width, *output.shape[1:]))
            apply(padded.flatten(0, 1), tmp, buf)
            output[: b * size].view(b, size, *output.shape[1:]).copy_(
                buf.view(b, width, *buf.shape[1:])[:, extra:]
            )
            ans = output
        else:
            ans = apply(query, md, output)
        att = ans[sl]
        if arm == "cold":
            saved.append([a.clone() for a in (q, key[sl], value[sl], att)])
            row = {}
        else:
            row = {}
            for name, a, ref in zip(
                ("q", "k", "v", "out"), (q, key[sl], value[sl], att), saved[j]
            ):
                d = (a.float() - ref.float()).abs()
                row[name] = [int(torch.count_nonzero(d)), float(d.amax())]
            if arm == "force_all" or (arm == "force_one" and j == 0):
                att.copy_(saved[j][3])
        if j == 0:
            ids = md.block_table[lane, : l // 64].long()
            full = kv_cache.index_select(0, ids).transpose(1, 2).reshape(l, 4, 256)
            if arm == "cold":
                saved[0].append(full.clone())
            row["kv_changed"] = int(torch.count_nonzero(full != saved[0][4]))
            k, v = full.double().chunk(2, -1)
            query64 = q[-1].double().reshape(4, 7, 128)
            scores = torch.einsum("hgd,thd->hgt", query64, k) * self.scale
            expected = torch.einsum("hgt,thd->hgd", scores.softmax(-1), v)
            row["fp64_last_max"] = float(
                (att[-1].double().reshape_as(expected) - expected).abs().max()
            )
        state["rows"].append(row)
        return ans

    def issue(prompts, tag, n, h):
        res = llm.generate(
            [
                {"prompt_token_ids": p, "cache_salt": tag + "-" + str(i)}
                for i, p in enumerate(prompts)
            ],
            SamplingParams(
                temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
            ),
            use_tqdm=False,
        )
        assert all(x.num_cached_tokens == h for x in res)
        return [list(x.outputs[0].token_ids) for x in res]

    for b in (2, 8):
        issue([[17] * 128] * b, f"warm{b}", 4, 0)
    FlashAttentionImpl.forward = trace
    try:
        for b, l, start, lane, p in CASES:
            ps = workload(data, b, l, start)[0][0]
            saved.clear()
            trials = []
            report["cases"].append(
                {"b": b, "l": l, "lane": lane, "prefix": p, "trials": trials}
            )
            for rep in range(2):
                order = [
                    "hot",
                    "extra64",
                    "extra128",
                    "fullwidth",
                    "force_one",
                    "force_all",
                ]
                random.Random(b + rep).shuffle(order)
                if rep == 0:
                    order.insert(0, "cold")
                for arm in order:
                    tag = f"{b}-{arm}-{rep}"
                    if arm != "cold":
                        issue([x[:p] + [100] for x in ps], tag, 1, 0)
                    state.update(spec=(b, l, p, lane, arm), rows=[])
                    ids = issue(ps, tag, 32, 0 if arm == "cold" else p)
                    rows = state["rows"]
                    state.clear()
                    assert len(rows) == 28
                    trials.append({"rep": rep, "arm": arm, "layer": rows, "ids": ids})
                    print("align", b, rep, arm, ids[lane][25], rows[0], flush=True)
                    Path(out).write_text(json.dumps(report, allow_nan=False))
    finally:
        FlashAttentionImpl.forward = native


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
