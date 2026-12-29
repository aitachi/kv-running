"""Post hoc paired diagnostic on every previously triggered batch."""
from engine_batch import BatchEngine, inputs
from engine_live import OUT, save
from engine_analysis import load
import sys
import time
import random
import torch
from pathlib import Path


def run(model):
    name = Path(model).name
    records = load(name, "-batch")["batches"]
    prompts = {r["key"]:r["ids"] for r in inputs(model)[432:]}
    e = BatchEngine(model, 256, batch=8, graph=True)
    rng = random.Random(168)
    out = dict(model=name, rows=[])
    e.batch([[19]*128]*8, "init", "plain", 0.)
    for i,b in enumerate(records):
        ix = b["early"]["retries"]
        if not ix:
            continue
        full = [prompts[k] for k in b["keys"]]
        order = ["subset","full"]
        rng.shuffle(order)
        row = dict(index=i, order=order, positions=ix)
        for a in order:
            batch = full if a=="full" else [full[k] for k in ix]
            start = time.perf_counter()
            answers, hits = e.batch(batch, f"repeat-{i}-{a}", "plain", 0.)
            ms = round(1000*(time.perf_counter()-start), 5)
            assert not any(hits)
            row[a] = dict(ms=ms, ids=answers, hits=hits)
        out["rows"].append(row)
        print(name, "retry", i, len(ix), flush=True)
    save(OUT/(name+"-retry.json"), out)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__=="__main__":
    run(sys.argv[1])
