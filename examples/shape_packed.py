"""End-to-end retry-stage timing on archived trigger masks. No cold answers used."""

import random
import sys
import time
from pathlib import Path

import torch
from engine_analysis import load
from engine_batch import BatchEngine, inputs
from engine_live import ROOT, save
from shape_queue import jobs, windows

OUT = ROOT / "results/shape"
OUT.mkdir(exist_ok=True)
MODES = ("full", "subset", "pack", "lane", "half", "tight")


def run(model):
    name = Path(model).name
    index = {r["key"]: r["ids"] for r in inputs(model)[432:]}
    batches = load(name, "-batch")["batches"]
    engine = BatchEngine(model, 256, batch=8, graph=True)
    rng = random.Random(971)
    report = {"model": name, "rows": []}
    for i in (1, 2, 4, 8):
        engine.batch([[17] * 1536] * i, f"init-{i}", "plain", 0.0)
    for rep in range(3):
        for offset, keys in windows(batches, 8):
            order = list(MODES)
            rng.shuffle(order)
            r = {"offset": offset, "keys": keys, "rep": rep, "order": order}
            for mode in order:
                torch.cuda.synchronize()
                torch.cuda.reset_peak_memory_stats()
                start = time.perf_counter()
                answers = {}
                groups = []
                for no, lanes in enumerate(jobs(keys, mode)):
                    anchor = next(t[0] for t in lanes if t is not None)
                    prompts = []
                    for j, ticket in enumerate(lanes):
                        i, k = ticket if ticket is not None else (anchor, j)
                        prompts.append(index[batches[i]["keys"][k]])
                    out, hits = engine.batch(
                        prompts, f"trial-{rep}-{offset}-{mode}-{no}", "plain", 0.0
                    )
                    if any(hits):
                        raise RuntimeError("contaminated exposure")
                    for ticket, y in zip(lanes, out):
                        if ticket is not None:
                            answers[ticket] = y
                    groups.append(
                        [
                            len(lanes),
                            sum(map(len, prompts)),
                            sum(
                                (len(p) + len(y) + 62) // 64
                                for p, y in zip(prompts, out)
                            ),
                        ]
                    )
                torch.cuda.synchronize()
                ms = round(1000 * (time.perf_counter() - start), 5)
                r[mode] = {
                    "ids": [answers[k] for k in keys],
                    "ms": ms,
                    "groups": groups,
                    "peak": torch.cuda.max_memory_allocated(),
                }
            report["rows"].append(r)
            save(OUT / (name + "-queue.json"), report)
            print(name, rep, offset, len(keys), flush=True)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    run(sys.argv[1])
