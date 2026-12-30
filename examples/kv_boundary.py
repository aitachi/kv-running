"""Matched page-boundary perturbations, no retry and no feedback from cold IDs."""

from shape_large import (
    LLM,
    Path,
    SamplingParams,
    gzip,
    json,
    random,
    sys,
    time,
    torch,
    vllm,
)
from vllm.v1.sample.sampler import Sampler


def run(model, filename, dest):
    with gzip.open(filename, "rt") as f:
        data = json.load(f)
    name = Path(model).name
    long = 6144 if "Smol" in name else 8192
    grid = [(4, 512, 32, 16), (4, 2048, 64, 32), (4, 4096, 64, 24), (2, long, 64, 8)]
    pool = data["tails"][88:128] + data["tails"][160:200]
    assert len({k for k, _ in pool}) == 80
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=long + 64,
        max_num_seqs=4,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=304,
        gpu_memory_utilization=0.85 if "7B" in name else 0.72,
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
    report = {
        "model": name,
        "version": vllm.__version__,
        "gpu": torch.cuda.get_device_name(),
        "batches": [],
    }
    native = Sampler.greedy_sample
    history = []

    def monitor(scores):
        first = native(scores)
        top = scores.gather(1, first.long().view(-1, 1))
        masked = scores.scatter(1, first.long().view(-1, 1), -torch.inf)
        runner, idx = masked.max(dim=-1)
        history.append((first.clone(), idx, top.flatten() - runner))
        return first

    def call(ps, tag, n, h):
        history.clear()
        torch.cuda.synchronize()
        t = time.perf_counter()
        out = llm.generate(
            [
                {"prompt_token_ids": p, "cache_salt": tag + "-" + str(i)}
                for i, p in enumerate(ps)
            ],
            SamplingParams(
                temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
            ),
            use_tqdm=False,
        )
        torch.cuda.synchronize()
        ms = (time.perf_counter() - t) * 1e3
        ids = [list(x.outputs[0].token_ids) for x in out]
        assert all(x.num_cached_tokens == h for x in out)
        y, r, g = [torch.stack(x).T.tolist() for x in zip(*history)]
        assert y == ids and all(len(a) == n for a in ids)
        return {"ids": y, "second": r, "gap": g, "ms": ms, "hit": h}

    Sampler.greedy_sample = staticmethod(monitor)
    try:
        for b in (2, 4):
            call([[17] * 128] * b, f"init{b}", 4, 0)
        rng = random.Random(14439)
        offset = 0
        for b, l, n, count in grid:
            for j in range(0, count, b):
                rows = pool[offset : offset + b]
                prompts = [data["base"][: l - len(t)] + t for _, t in rows]
                assert all(
                    len(p) == l and p[: l - 256] == prompts[0][: l - 256]
                    for p in prompts
                )
                order = [0, 256, 320, 384]
                rng.shuffle(order)
                row = {
                    "b": b,
                    "l": l,
                    "n": n,
                    "keys": [k for k, _ in rows],
                    "order": order,
                }
                for s in order:
                    tag = f"block-{offset}-{s}"
                    hit = l - s if s else 0
                    prime = (
                        call([p[:hit] + [100] for p in prompts], tag, 1, 0)["ms"]
                        if hit
                        else 0.0
                    )
                    a = call(prompts, tag, n, hit)
                    a["prime"] = prime
                    row[str(s)] = a
                    print("split", l, offset, s, round(a["ms"]), flush=True)
                report["batches"].append(row)
                offset += b
                tmp = Path(dest + ".tmp")
                tmp.write_text(json.dumps(report, allow_nan=False))
                tmp.replace(dest)
    finally:
        Sampler.greedy_sample = staticmethod(native)


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
