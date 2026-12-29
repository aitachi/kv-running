"""Paired replay of all previously triggered batches, no reference feedback."""

import random
import sys
import time
from pathlib import Path

import torch
from engine_analysis import load
from engine_batch import BatchEngine, inputs
from engine_live import ROOT, save
from shape_plan import build

OUT = ROOT / "results/shape"
OUT.mkdir(exist_ok=True)
MODES = ("subset", "slot", "aligned", "bucket", "full")


def run(model):
    name = Path(model).name
    index = {r["key"]: r["ids"] for r in inputs(model)[432:]}
    triggers = [
        (i, b)
        for i, b in enumerate(load(name, "-batch")["batches"])
        if b["early"]["retries"]
    ]
    engine = BatchEngine(model, 256, batch=8, graph=True)
    rng = random.Random(8103)
    report = {"model": name, "rows": []}
    for i in (1, 2, 8):
        engine.batch([[17] * 128] * i, f"init-{i}", "plain", 0.0)
    for rep in range(2):
        rng.shuffle(triggers)
        for i, b in triggers:
            group = [index[k] for k in b["keys"]]
            pos = b["early"]["retries"]
            order = list(MODES)
            rng.shuffle(order)
            r = {
                "batch": i,
                "rep": rep,
                "pos": pos,
                "lengths": list(map(len, group)),
                "order": order,
            }
            for mode in order:
                torch.cuda.reset_peak_memory_stats()
                start = time.perf_counter()
                seq, take = build(group, pos, mode)
                outputs, hits = engine.batch(
                    seq, f"case-{rep}-{i}-{mode}", "plain", 0.0
                )
                picked = [outputs[k] for k in take]
                ms = round(1000 * (time.perf_counter() - start), 5)
                if any(hits):
                    raise RuntimeError("cold reference contaminated")
                r[mode] = {
                    "ids": picked,
                    "ms": ms,
                    "hits": hits,
                    "peak": torch.cuda.max_memory_allocated(),
                    "steps": list(map(len, outputs)),
                    "prefill": sum(map(len, seq)),
                }
            report["rows"].append(r)
            if len(report["rows"]) % 6 == 0 or len(report["rows"]) == len(triggers) * (
                rep + 1
            ):
                save(OUT / (name + ".json"), report)
                print(name, len(report["rows"]), flush=True)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    run(sys.argv[1])
