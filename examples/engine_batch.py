"""Eight-way offline paired batch trial with per-request early termination."""
from engine_live import Engine, ROOT, OUT, SENTINEL, SamplingParams, inputs, save
from pathlib import Path
import random
import json
import sys
import time
import torch


class BatchEngine(Engine):
    def choose(self, logits):
        if self.mode == "plain":
            return self.original(logits)
        v, k = logits.topk(2, dim=-1)
        self.steps += len(v)
        return torch.where((v[:, 0]-v[:, 1]) > self.tau, k[:, 0], SENTINEL)

    def batch(self, prompts, salt, mode, tau, limit=8):
        self.mode, self.tau, self.steps = mode, tau, 0
        opts = SamplingParams(temperature=0., max_tokens=limit, detokenize=False,
                              stop_token_ids=[SENTINEL] if mode == "early" else [])
        outputs = self.llm.generate([dict(prompt_token_ids=ids, cache_salt=f"{salt}-{i}")
                                     for i, ids in enumerate(prompts)], opts, use_tqdm=False)
        answers = [list(x.outputs[0].token_ids) for x in outputs]
        if mode == "early" and self.steps != sum(map(len, answers)):
            raise RuntimeError(("unexpected chunking", self.steps, list(map(len, answers))))
        return answers, [x.num_cached_tokens for x in outputs]


def run(model):
    name = Path(model).name
    tau = json.loads((OUT/(name+".json")).read_text())["tau"]
    rows = inputs(model)[432:]
    e = BatchEngine(model, 256, batch=8, graph=True)
    rng = random.Random(420)
    report = dict(model=name, tau=tau, batches=[])
    for mode in ("plain", "early"):
        e.batch([[19]*128]*8, mode, mode, 1.)
    for i in range(0, len(rows), 8):
        group = rows[i:i+8]
        prompts = [r["ids"] for r in group]
        primes = [r["ids"][:r["prefix"]]+[100] for r in group]
        order = ["cold", "warm", "early"]
        rng.shuffle(order)
        row = dict(keys=[r["key"] for r in group], order=order, prefix=group[0]["prefix"])
        for mode in order:
            key = f"{mode}-{i}"
            if mode != "cold":
                e.batch(primes, key, "plain", tau, 1)
            start = time.perf_counter()
            draft, hits = e.batch(prompts, key, "early" if mode == "early" else "plain", tau)
            retries = [j for j, a in enumerate(draft) if mode == "early" and a[-1] == SENTINEL]
            final = draft.copy()
            if retries:
                corrected, fresh = e.batch([prompts[j] for j in retries], key+"-redo", "plain", tau)
                assert not any(fresh)
                for j, ids in zip(retries, corrected):
                    final[j] = ids
            elapsed = round(1000*(time.perf_counter()-start), 5)
            if hits != [0 if mode == "cold" else row["prefix"]]*len(group):
                raise ValueError(("invalid exposure", i, mode, hits))
            row[mode] = dict(ms=elapsed, ids=final, hits=hits, retries=retries,
                             steps=list(map(len, draft)))
        report["batches"].append(row)
        if i % 40 == 0 or i+8 == len(rows):
            print(name, "batch", i+8, elapsed, flush=True)
            save(OUT/(name+"-batch.json"), report)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    run(sys.argv[1])
