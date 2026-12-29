"""One-worker trace replay. Measured engine service times advance a virtual clock."""

import random
import sys
import time
from pathlib import Path

import torch
from engine_analysis import load
from engine_batch import BatchEngine, inputs
from engine_live import ROOT, save
from shape_queue import dispatch


def run(model):
    name = Path(model).name
    index = {r["key"]: r["ids"] for r in inputs(model)[432:]}
    batches = load(name, "-batch")["batches"]
    e = BatchEngine(model, 256, batch=8, graph=True)
    rng = random.Random(82)
    report = {"model": name, "trials": []}
    for i in (1, 2, 4, 8):
        e.batch([[17] * 1536] * i, f"init-{i}", "plain", 0.0)
    order = [(s, a) for s in (0, 50, 250) for a in ("full", "subset", "ready")]
    rng.shuffle(order)
    for spacing, policy in order:
        clock = 0.0
        pending = [(i, j) for i, x in enumerate(batches) for j in x["early"]["retries"]]
        calls = []
        while pending:
            t = time.perf_counter()
            clock, real, width = dispatch(pending, clock, spacing, policy)
            if policy == "full" or (
                policy == "ready" and len({i for i, j in real}) == 1
            ):
                lanes = [
                    (real[0][0], k) if (real[0][0], k) in real else None
                    for k in range(8)
                ]
            else:
                lanes = real + [None] * (width - len(real))
            prompts = [
                index[batches[i]["keys"][j]]
                for i, j in (
                    x if x is not None else (real[0][0], k) for k, x in enumerate(lanes)
                )
            ]
            ids, hits = e.batch(
                prompts, f"dyn-{spacing}-{policy}-{len(calls)}", "plain", 0.0
            )
            assert not any(hits)
            answers = {x: y for x, y in zip(lanes, ids) if x is not None}
            elapsed = 1000 * (time.perf_counter() - t)
            calls.append(
                {
                    "start": clock,
                    "ms": elapsed,
                    "keys": real,
                    "width": width,
                    "ids": [answers[k] for k in real],
                }
            )
            clock += elapsed
            pending = pending[len(real) :]
        report["trials"].append({"spacing": spacing, "policy": policy, "calls": calls})
        print(name, spacing, policy, len(calls), round(clock), flush=True)
        save(ROOT / "results/shape" / (name + "-ready.json"), report)


if __name__ == "__main__":
    try:
        run(sys.argv[1])
    finally:
        if torch.distributed.is_initialized():
            torch.distributed.destroy_process_group()
