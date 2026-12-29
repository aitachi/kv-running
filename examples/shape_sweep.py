"""Paired window sweep on true triggers. Source interarrival is a sensitivity model."""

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


def run(model):
    name = Path(model).name
    index = {r["key"]: r["ids"] for r in inputs(model)[432:]}
    batches = load(name, "-batch")["batches"]
    engine = BatchEngine(model, 256, batch=8, graph=True)
    rng = random.Random(831)
    report = {"model": name, "rows": []}
    engine.batch([[17] * 1536] * 8, "init", "plain", 0.0)
    for rep in range(2):
        schedules = [1, 2, 4, 8, 16, 75]
        rng.shuffle(schedules)
        for size in schedules:
            row = {"rep": rep, "size": size, "windows": []}
            for offset, keys in windows(batches, size):
                start = time.perf_counter()
                calls = []
                for j, lanes in enumerate(jobs(keys, "pack")):
                    anchor = lanes[0][0]
                    group = [
                        index[batches[i]["keys"][p]]
                        for i, p in (
                            x if x is not None else (anchor, k)
                            for k, x in enumerate(lanes)
                        )
                    ]
                    ids, hits = engine.batch(
                        group, f"r{rep}-{size}-{offset}-{j}", "plain", 0.0
                    )
                    if any(hits):
                        raise RuntimeError("cache hit")
                    real = [k for k, x in enumerate(lanes) if x is not None]
                    calls.append(
                        {
                            "keys": [lanes[k] for k in real],
                            "ids": [ids[k] for k in real],
                            "elapsed": 1000 * (time.perf_counter() - start),
                        }
                    )
                row["windows"].append(
                    {
                        "first": offset,
                        "end": min(offset + size, len(batches)) - 1,
                        "calls": calls,
                    }
                )
            report["rows"].append(row)
            print(name, rep, size, flush=True)
            save(OUT / (name + "-sweep.json"), report)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    run(sys.argv[1])
