"""Measure a constrained or minimum full-width KV pool. Split only if a packed job would exceed it."""

from shape_large import (
    GRID,
    LLM,
    Path,
    SamplingParams,
    gzip,
    json,
    make_jobs,
    sys,
    time,
    torch,
    vllm,
    workload,
)


def run(model, filename, dest, policy="slim"):
    # One non-allocatable null block in this version of vLLM.
    floor = 1 + max(b * ((size + n + 62) // 64) for b, size, n, _ in GRID)
    limit = {"slim": 144, "fit": floor}[policy]
    with gzip.open(filename, "rt") as f:
        data = json.load(f)
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=8704,
        max_num_seqs=8,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=limit,
        gpu_memory_utilization=0.92,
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
    core = llm.llm_engine.engine_core.engine_core
    blocks = len(core.scheduler.kv_cache_manager.block_pool.blocks)
    assert blocks == limit
    runner = core.model_executor.driver_worker.worker.model_runner
    stores = {
        t.untyped_storage().data_ptr(): t.untyped_storage().nbytes()
        for t in runner.kv_caches
    }
    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "blocks": blocks,
        "bytes": sum(stores.values()),
        "rows": [],
    }

    def issue(prompts, tag, n):
        opts = SamplingParams(
            temperature=0.0, max_tokens=n, ignore_eos=True, detokenize=False
        )
        ans = llm.generate(
            [
                {"prompt_token_ids": p, "cache_salt": f"{tag}-{i}"}
                for i, p in enumerate(prompts)
            ],
            opts,
            use_tqdm=False,
        )
        if any(
            x.num_cached_tokens != 0 or len(x.outputs[0].token_ids) != n for x in ans
        ):
            raise ValueError("unexpected preemption or hit")
        return [list(x.outputs[0].token_ids) for x in ans]

    for b in (1, 2, 4, 8):
        issue([[17] * 512] * b, f"warm-{b}", 8)
    rows = json.loads(Path("large.json").read_text())["rows"]
    assert len(rows) == sum(x[-1] for x in GRID)
    start = 0
    for i, src in enumerate(rows):
        b, size, n = src["b"], src["size"], src["n"]
        group, keys = workload(data, b, size, start)
        start += b * b
        assert keys == src["keys"]
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        t = time.perf_counter()
        mode = "pack" if b * ((size + n + 62) // 64) <= blocks - 1 else "half"
        out = [None] * b
        for j, (prompts, destinations) in enumerate(
            make_jobs(group, src["chosen"], mode)
        ):
            assert len(prompts) * ((size + n + 62) // 64) <= blocks - 1
            ids = issue(prompts, f"small-{i}-{j}", n)
            for a, k in destinations:
                out[a] = ids[k]
        torch.cuda.synchronize()
        ms = round(1000 * (time.perf_counter() - t), 4)
        report["rows"].append(
            {
                "i": i,
                "mode": mode,
                "ids": out,
                "ms": ms,
                "peak": torch.cuda.max_memory_allocated(),
            }
        )
        print("slim", i, mode, ms, flush=True)
        Path(dest).write_text(json.dumps(report))


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
