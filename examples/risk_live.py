"""Single engine and real loopback HTTP clients. Never bind externally."""

import gzip
import http.client
import json
import os
import queue
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from risk_gate import CAP, decide, expand, optimize, train

mode = sys.argv[3]
os.environ.update(
    HF_HUB_OFFLINE="1",
    VLLM_USE_V2_MODEL_RUNNER="0",
    VLLM_ENABLE_V1_MULTIPROCESSING="0",
    VLLM_USE_FLASHINFER_SAMPLER="0",
    VLLM_BATCH_INVARIANT=str(int(mode == "bi")),
    TOKENIZERS_PARALLELISM="false",
)
import torch
import vllm
from vllm import LLM, SamplingParams
from vllm.v1.sample.sampler import Sampler

now = time.perf_counter


def serve(prompts, arrivals, b, execute, schedule=None):
    inbox = queue.Queue()
    aborted = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            i, p = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            reply = queue.Queue()
            inbox.put((i, p, reply))
            until = now() + 360
            while True:
                if aborted.is_set():
                    self.send_error(503)
                    return
                try:
                    answer = json.dumps(reply.get(timeout=0.5)).encode()
                    break
                except queue.Empty:
                    if now() >= until:
                        raise
            self.send_response(200)
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

    class Server(ThreadingHTTPServer):
        request_queue_size = 128

    with Server(("127.0.0.1", 0), Handler) as srv, ExitStack() as cleanup:
        thread = threading.Thread(
            target=srv.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        thread.start()
        cleanup.callback(thread.join)
        cleanup.callback(srv.shutdown)

        def send(i):
            time.sleep(max(0, start + arrivals[i] / 1000 - now()))
            sent = now()
            with_conn = http.client.HTTPConnection(*srv.server_address, timeout=400)
            with_conn.request("POST", "/", json.dumps([i, prompts[i]]))
            ids = json.loads(with_conn.getresponse().read())
            end = now()
            with_conn.close()
            return [1000 * (sent - start), 1000 * (end - start), ids]

        rows = []
        pending = {}
        with ThreadPoolExecutor(max_workers=len(prompts)) as pool:
            start = now() + 0.1
            futures = [pool.submit(send, i) for i in range(len(prompts))]
            if schedule is not None:

                def clock():
                    return 1000 * (now() - start)

                def receive(first, wait):
                    end = clock() + wait if wait is not None else None
                    keys = range(first, first + b)
                    while not all(k in pending for k in keys):
                        try:
                            i, p, q = inbox.get(
                                timeout=45
                                if end is None
                                else max(0, (end - clock()) / 1000)
                            )
                        except queue.Empty:
                            if end is None:
                                raise
                            return None
                        pending[i] = (p, q)
                    return [pending[i][0] for i in keys]

                def reply(idx, ids):
                    pending.pop(idx)[1].put(ids)

                try:
                    rows = schedule((receive, reply, clock))
                except BaseException:
                    aborted.set()
                    raise
            else:
                for j in range(0, len(prompts), b):
                    keys = range(j, j + b)
                    while not all(k in pending for k in keys):
                        i, p, q = inbox.get(timeout=45)
                        pending[i] = (p, q)
                    group = [pending.pop(k) for k in keys]
                    t = now()
                    row = execute([p for p, _ in group])
                    row.update(ms=1000 * (now() - t), start=1000 * (t - start))
                    rows.append(row)
                    for (_, q), ids in zip(group, row["final"]):
                        q.put(ids)
            clients = [f.result() for f in futures]

    if schedule is not None:
        return rows, [x[:2] for x in clients], [x[2] for x in clients]
    assert [c[2] for c in clients] == [x for r in rows for x in r["final"]]
    return rows, [x[:2] for x in clients]


def run(model, filename, variant, dest):
    with gzip.open(filename, "rt") as f:
        data = json.load(f)
    name = Path(model).name
    long = 6144 if "Smol" in name else 8192
    grid = [
        (4, 512, 32, 16, 16),
        (4, 2048, 64, 16, 32),
        (4, 4096, 64, 16, 16),
        (2, long, 64, 8, 8),
    ]
    blocks = 261 if variant in ("fit", "sparse", "fresh") else 304
    llm = LLM(
        model=model,
        dtype="float16",
        max_model_len=long + 64,
        max_num_seqs=4,
        max_num_batched_tokens=16384,
        block_size=64,
        num_gpu_blocks_override=blocks,
        gpu_memory_utilization=0.92 if "7B" in name else 0.72,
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
    core = llm.llm_engine.engine_core.engine_core
    runner = core.model_executor.driver_worker.worker.model_runner
    assert len(core.scheduler.kv_cache_manager.block_pool.blocks) == blocks
    kv = sum(
        {
            t.untyped_storage().data_ptr(): t.untyped_storage().nbytes()
            for t in runner.kv_caches
        }.values()
    )
    output = Path(dest)
    report = {
        "model": name,
        "version": vllm.__version__,
        "torch": torch.__version__,
        "gpu": torch.cuda.get_device_name(),
        "mode": variant,
        "kv": kv,
        "blocks": blocks,
        "grid": grid,
        "trace": data["start"],
        "cal": [],
        "tests": [],
    }

    def save():
        tmp = output.with_suffix(".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(output)

    native = Sampler.greedy_sample
    records = []

    mask = None

    def monitor(logits):
        best = native(logits)
        if mask is not None and not mask[len(records)]:
            records.append((best, None))
            return best
        v = logits.topk(2, dim=-1).values
        records.append((best, v[:, 0] - v[:, 1]))
        return best

    def issue(prompts, n, tag, audit=False, cold=False):
        records.clear()
        if audit:
            Sampler.greedy_sample = staticmethod(monitor)
        try:
            ans = llm.generate(
                [
                    {"prompt_token_ids": p, "cache_salt": tag + "-" + str(i)}
                    for i, p in enumerate(prompts)
                ],
                SamplingParams(
                    temperature=0, max_tokens=n, ignore_eos=True, detokenize=False
                ),
                use_tqdm=False,
            )
            ids = [list(x.outputs[0].token_ids) for x in ans]
            hits = [x.num_cached_tokens for x in ans]
            assert all(len(x) == n for x in ids) and (not cold or not any(hits))
            gaps = None
            if audit:
                assert torch.stack([x for x, _ in records]).T.tolist() == ids
                if mask is None:
                    gaps = torch.stack([x for _, x in records]).T.tolist()
                else:
                    active = [x for _, x in records if x is not None]
                    values = iter(torch.stack(active).tolist() if active else [])
                    gaps = list(
                        map(
                            list,
                            zip(
                                *(
                                    next(values) if v else [-1.0] * len(ids)
                                    for v in mask
                                )
                            ),
                        )
                    )
            return ids, hits, gaps
        finally:
            Sampler.greedy_sample = staticmethod(native)

    for b in (2, 4):
        issue([[17] * 128] * b, 4, "warmup" + str(b), variant != "bi")

    def inputs(start, count, l):
        tails = data["tails"][start : start + count]
        assert len(tails) == count
        return [data["base"][: l - len(t)] + t for k, t in tails], [k for k, t in tails]

    if variant == "normal":
        offset = 0
        for b, l, n, cal, _ in grid:
            prompts, keys = inputs(offset, cal, l)
            for j in range(0, cal, b):
                ps = prompts[j : j + b]
                salt = "cal" + str(offset + j)
                cold = issue(ps, n, salt + "c", cold=True)[0]
                issue([p[: l - 256] + [100] for p in ps], 1, salt)
                draft, hits, gaps = issue(ps, n, salt, True)
                report["cal"].append(
                    {
                        "keys": keys[j : j + b],
                        "l": l,
                        "cold": cold,
                        "draft": draft,
                        "hits": hits,
                        "gaps": gaps,
                    }
                )
                print("cal", l, j, sum(a != b for a, b in zip(draft, cold)), flush=True)
                save()
            offset += cal
        levels = train(report["cal"])
    elif variant == "fresh":
        normal = json.loads(
            output.with_name(
                output.name.replace("-fresh.json", "-normal.json")
            ).read_text()
        )
        levels = optimize(expand(normal))
    elif variant == "sparse":
        levels = optimize(
            json.loads(
                output.with_name(
                    output.name.replace("-sparse.json", "-normal.json")
                ).read_text()
            )["cal"]
        )
    elif variant == "fit":
        levels = json.loads(
            output.with_name(
                output.name.replace("-fit.json", "-normal.json")
            ).read_text()
        )["levels"]
    else:
        levels = None
    report["levels"] = levels
    print("levels", levels, flush=True)
    offset = sum(x[3] for x in grid)
    if variant == "sparse":
        data["tails"] = data["tails"][72:]
    if variant == "fresh":
        data["tails"] = data["tails"][144:]
    rng = random.Random(177 if variant == "sparse" else 154)
    for b, l, n, _, count in grid:
        prompts, keys = inputs(offset, count, l)
        assert all(len(p) == l for p in prompts)
        offsets = data["arrivals"][offset - 56 : offset - 56 + count]
        arrivals = [x - offsets[0] for x in offsets]
        arms = {
            "normal": ["cold", "hot", "fixed", "adaptive"],
            "fit": ["adaptive"],
            "sparse": ["cold", "hot", "fixed", "adaptive"],
            "fresh": ["cold", "hot", "fixed", "adaptive"],
            "bi": ["cold", "hot"],
        }[variant]
        rng.shuffle(arms)
        for arm in arms:
            tag = str(l) + arm
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            t = now()
            if arm != "cold":
                issue([p[: l - 256] + [100] for p in prompts[:b]], 1, tag)
            prime = 1000 * (now() - t)
            seq = 0

            mask = (
                [levels[i * 4 // n] >= 0 for i in range(n)]
                if variant in ("sparse", "fresh") and arm == "adaptive"
                else None
            )

            def execute(ps, arm=arm, n=n, tag=tag):
                nonlocal seq
                seq += 1
                cold = arm == "cold"
                ids, hits, gaps = issue(
                    ps,
                    n,
                    tag + str(seq) if cold else tag,
                    arm in ("adaptive", "fixed"),
                    cold,
                )
                selected = (
                    decide(gaps, levels if arm == "adaptive" else [CAP, CAP])
                    if gaps
                    else []
                )
                final = ids.copy()
                t = now()
                if selected:
                    alt = issue(ps, n, tag + "r" + str(seq), cold=True)[0]
                    for k in selected:
                        final[k] = alt[k]
                return {
                    "draft": ids,
                    "final": final,
                    "hits": hits,
                    "gaps": gaps,
                    "selected": selected,
                    "retry_ms": 1000 * (now() - t) if selected else 0,
                }

            rows, clients = serve(prompts, arrivals, b, execute)
            report["tests"].append(
                {
                    "arm": arm,
                    "l": l,
                    "n": n,
                    "b": b,
                    "keys": keys,
                    "prime": prime,
                    "arrivals": arrivals,
                    "clients": clients,
                    "rows": rows,
                    "peak": torch.cuda.max_memory_allocated(),
                }
            )
            print(
                "done",
                l,
                arm,
                len(clients),
                sum(len(x["selected"]) for x in rows),
                round(clients[-1][1]),
                flush=True,
            )
            save()
        # Legacy A and B archives restarted the same IDs and offsets at each length.
        # Preserve that matched design only there. C consumes each position once.
        if variant == "fresh":
            offset += count


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
