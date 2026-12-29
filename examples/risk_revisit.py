"""Revisit the original 120 held-out prompts using separately calibrated levels."""

from risk_gate import CAP, decide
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
    workload,
)
from shape_queue import jobs
from vllm.v1.sample.sampler import Sampler

# Width, input length, output length, source batches within a ready window.
GRID = [(2, 512, 32, 8), (4, 2048, 64, 8), (8, 2048, 64, 8), (2, 8192, 128, 4)]


def run(model, filename, calibration, dest):
    levels = json.loads(Path(calibration).read_text())["levels"]
    with gzip.open(filename, "rt") as f:
        data = json.load(f)
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=8704,
        max_num_seqs=8,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=304,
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
    native = Sampler.greedy_sample
    records = []

    def monitor(logits):
        best = native(logits)
        vals = logits.topk(2, dim=-1).values
        records.append((best, vals[:, 0] - vals[:, 1]))
        return best

    def issue(prompts, tag, n, expected=0, audit=False):
        records.clear()
        if audit:
            Sampler.greedy_sample = staticmethod(monitor)
        try:
            opts = SamplingParams(
                temperature=0.0, max_tokens=n, ignore_eos=True, detokenize=False
            )
            outputs = llm.generate(
                [
                    {"prompt_token_ids": p, "cache_salt": f"{tag}-{i}"}
                    for i, p in enumerate(prompts)
                ],
                opts,
                use_tqdm=False,
            )
            ids = [list(x.outputs[0].token_ids) for x in outputs]
            if any(x.num_cached_tokens != expected for x in outputs) or any(
                len(x) != n for x in ids
            ):
                raise ValueError("invalid prefill exposure")
            if not audit:
                return ids
            tracked = torch.stack([y for y, _ in records]).T.tolist()
            if tracked != ids:
                raise RuntimeError("lane order changed")
            gaps = torch.stack([g for _, g in records]).T.tolist()
            return ids, gaps
        finally:
            Sampler.greedy_sample = staticmethod(native)

    report = {
        "model": Path(model).name,
        "version": vllm.__version__,
        "levels": levels,
        "windows": [],
    }
    for b in (1, 2, 4, 8):
        issue([[17] * 128] * b, f"pre-{b}", 4, audit=True)
    rng = random.Random(810)
    start = 330
    for w, (b, size, n, depth) in enumerate(GRID):
        group = []
        keys = []
        for i in range(depth):
            rows, idx = workload(data, b, size, start)
            group.append(rows[0])
            keys += idx[:b]
            start += b
        # Prime only complete example pages shared by the entire window.
        prefix = 0
        while prefix + 64 < size and all(
            p[prefix : prefix + 64] == group[0][0][prefix : prefix + 64]
            for row in group
            for p in row
        ):
            prefix += 64
        assert prefix > 0
        row = {
            "b": b,
            "size": size,
            "n": n,
            "depth": depth,
            "keys": keys,
            "prefix": prefix,
            "source": [],
        }

        for i, prompts in enumerate(group):
            order = ["warm", "draft"]
            rng.shuffle(order)
            r = {"order": order}
            for mode in order:
                tag = f"w{w}-{i}-{mode}"
                if mode != "cold":
                    t = time.perf_counter()
                    issue([x[:prefix] + [100] for x in prompts], tag, 1)
                    r[mode + "_prime_ms"] = 1000 * (time.perf_counter() - t)
                t = time.perf_counter()
                ans = issue(
                    prompts, tag, n, 0 if mode == "cold" else prefix, mode == "draft"
                )
                if mode == "draft":
                    ans, gaps = ans
                    r["gaps"] = gaps

                r[mode] = {"ms": 1000 * (time.perf_counter() - t), "ids": ans}
            row["source"].append(r)
        policies = {"fixed": [CAP, CAP], "adaptive": levels, "tie": [0.0, 0.0]}
        order = list(policies)
        rng.shuffle(order)
        row["order"] = order
        for mode in order:
            t = time.perf_counter()
            tickets = [
                (i, j)
                for i, s in enumerate(row["source"])
                for j in decide(s["gaps"], policies[mode])
            ]
            final = [s["draft"]["ids"].copy() for s in row["source"]]
            runs = []
            for no, lanes in enumerate(jobs(tickets, "pack", b) if tickets else []):
                anchor = next(x[0] for x in lanes if x is not None)
                prompts = [
                    group[i][j]
                    for i, j in (
                        ticket if ticket is not None else (anchor, k)
                        for k, ticket in enumerate(lanes)
                    )
                ]
                ids = issue(prompts, f"redo-{w}-{mode}-{no}", n)
                for k, ticket in enumerate(lanes):
                    if ticket is not None:
                        i, j = ticket
                        final[i][j] = ids[k]
                runs.append([len(lanes), 1000 * (time.perf_counter() - t)])
            row[mode] = {
                "ms": 1000 * (time.perf_counter() - t),
                "ids": final,
                "tickets": tickets,
                "runs": runs,
            }
            print(
                "live",
                b,
                size,
                n,
                len(tickets),
                mode,
                len(runs),
                round(row[mode]["ms"]),
                flush=True,
            )
        report["windows"].append(row)
        Path(dest).write_text(json.dumps(report, allow_nan=False))


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
