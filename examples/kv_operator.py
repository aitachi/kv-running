"""Trace and exchange activations in an isolated single-GPU runner."""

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


def run(model, src, out, reference=None):
    with gzip.open(src, "rt") as f:
        data = json.load(f)
    cases = CASES
    if reference:
        batches = json.loads(Path(reference).read_text())["batches"]
        cases = [
            (w["b"], w["l"], i, j, w["l"] - w["s"])
            for i, w in enumerate(batches)
            for j, (x, y) in enumerate(zip(w["cold"]["ids"], w["hot"]["ids"]))
            if x != y
        ]
        if not cases:
            cases = [
                (w["b"], w["l"], i, 0, w["l"] - w["s"])
                for i, w in enumerate(batches)
                if i in (0, 8, 16, 24, 32)
            ]
    else:
        assert vllm.__version__ == "0.28.0"
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=((6144 if "Smol" in model else 8192) + 64) if reference else 8704,
        max_num_seqs=4 if reference else 8,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=304,
        gpu_memory_utilization=0.72 if reference else 0.81,
        enable_prefix_caching=True,
        async_scheduling=False,
        disable_log_stats=True,
        generation_config="vllm",
        compilation_config={
            "mode": 0,
            "cudagraph_mode": "FULL_DECODE_ONLY",
            "cudagraph_capture_sizes": [1, 2, 4] if reference else [1, 2, 4, 8],
        },
    )
    runner = llm.llm_engine.engine_core.engine_core.model_executor.driver_worker.worker.model_runner
    a, b2 = runner.get_model().model.layers[:2]
    state = {}
    saved = {}
    hooks = []
    report = {
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "model": Path(model).name,
        "cases": [],
    }

    def record(name, x):
        if not state or x.ndim != 2 or x.size(0) <= 8:
            return
        size = state["width"]
        assert x.size(0) == size * b
        end = (lane + 1) * size
        y = x[end - (l - p) : end]
        arm = state["arm"]
        if arm in ("cold", "hot"):
            saved[arm, name] = y.clone()
        if name == state.get("patch"):
            y.copy_(saved[state["donor"], name])
        d = (y.float() - saved["cold", name].float()).abs()
        state["rows"][name] = [
            int(torch.count_nonzero(d)),
            float(d.max()),
            float(torch.linalg.vector_norm(d)),
        ]

    def install(name, m):
        def hook(mod, args, out):
            if not state:
                return
            # RoPE can be a shared singleton across all layers.
            if name.startswith("rope") and (
                name in state["rows"] or ("qkv2" in state["rows"]) != (name == "rope2")
            ):
                return
            if name == "o":
                record("attention", args[0])
            if isinstance(out, tuple):
                record(name, out[0])
                if len(out) > 1 and torch.is_tensor(out[1]):
                    record(name + "_aux", out[1])
            else:
                record(name, out)

        hooks.append(m.register_forward_hook(hook))

    modules = {
        "norm1": a.input_layernorm,
        "qkv1": a.self_attn.qkv_proj,
        "rope1": a.self_attn.rotary_emb,
        "o": a.self_attn.o_proj,
        "post": a.post_attention_layernorm,
        "up": a.mlp.gate_up_proj,
        "act": a.mlp.act_fn,
        "down": a.mlp.down_proj,
        "norm2": b2.input_layernorm,
        "qkv2": b2.self_attn.qkv_proj,
        "rope2": b2.self_attn.rotary_emb,
    }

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

    for b in (2, 4) if reference else (2, 8):
        issue([[17] * 128] * b, f"warm{b}", 4, 0)
    for name, m in modules.items():
        install(name, m)
    try:
        for b, l, start, lane, p in cases:
            if reference:
                tails = dict(data["tails"])
                ps = [
                    data["base"][: l - len(tails[k])] + tails[k]
                    for k in batches[start]["keys"]
                ]
            else:
                ps = workload(data, b, l, start)[0][0]
            first = None
            saved.clear()
            trials = []
            report["cases"].append(
                {
                    "b": b,
                    "l": l,
                    "lane": lane,
                    "prefix": p,
                    "trials": trials,
                    "start": start,
                }
            )
            for rep in range(2):
                order = ["repair", "inject", "sham", "full", "page", "half"]
                random.Random(b + rep).shuffle(order)
                for arm in ["cold", "hot"] + order:
                    if arm not in ("cold", "hot") and first not in (
                        "o",
                        "up",
                        "down",
                        "qkv2",
                        "qkv1",
                    ):
                        continue
                    tag = f"{b}-{arm}-{rep}-{start}-{lane}"
                    hot = arm not in ("cold", "inject")
                    if hot:
                        issue([x[:p] + [100] for x in ps], tag, 1, 0)
                    state.update(arm=arm, width=l - p if hot else l, rows={})
                    if arm in ("repair", "inject", "sham"):
                        state.update(
                            patch=first, donor="cold" if arm == "repair" else "hot"
                        )
                    if arm in ("full", "page", "half"):
                        m = modules[first]
                        native = m.forward

                        def pad(x, native=native, b=b, l=l, arm=arm):
                            if x.shape[0] <= 8:
                                return native(x)
                            n = {
                                "full": b * l,
                                "page": x.shape[0] + 64,
                                "half": max(x.shape[0], b * l // 2),
                            }[arm]
                            y, bias = native(
                                torch.nn.functional.pad(x, (0, 0, 0, n - x.shape[0]))
                            )
                            return y[: x.shape[0]], bias

                        m.forward = pad
                    try:
                        ids = issue(ps, tag, 32, p if hot else 0)
                    finally:
                        if arm in ("full", "page", "half"):
                            m.forward = native
                    rows = state["rows"]
                    state.clear()
                    assert "rope2" in rows
                    if arm == "hot":
                        first = next((k for k, v in rows.items() if v[0]), None)
                        print("first", b, first, rows, flush=True)
                        assert reference or first in (
                            "o",
                            "up",
                            "down",
                            "qkv2",
                            "qkv1",
                        ), first
                    trials.append({"rep": rep, "arm": arm, "rows": rows, "ids": ids})
                    print("operator", b, rep, arm, ids[lane][25], flush=True)
                    Path(out).write_text(json.dumps(report, allow_nan=False))
    finally:
        for h in hooks:
            h.remove()


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
