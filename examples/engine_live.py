"""Single-process, serial vLLM 0.30.0 experiment. Never install hooks in a shared server."""
import os
os.environ.update(VLLM_USE_V2_MODEL_RUNNER="0", VLLM_ENABLE_V1_MULTIPROCESSING="0", VLLM_USE_FLASHINFER_SAMPLER="0",
                  VLLM_BATCH_INVARIANT="0", HF_HUB_OFFLINE="1")
import sys
import time
import json
import math
import random
from pathlib import Path

import torch
import vllm
from vllm import LLM, SamplingParams
from vllm.v1.sample.sampler import Sampler
from engine_analysis import fit

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "engine"
OUT.mkdir(exist_ok=True)
SENTINEL = 40017


class Engine:
    def __init__(self, model, blocks, batch=1, graph=False):
        assert vllm.__version__ == "0.30.0"
        kwargs = {"max_num_batched_tokens": 16384} if batch > 1 else {}
        if graph and batch == 1:
            kwargs["kernel_config"] = {"enable_jit_warmup": False}
        if graph:
            kwargs["compilation_config"] = dict(mode=0, cudagraph_mode="FULL_DECODE_ONLY",
                                                 cudagraph_capture_sizes=[1] if batch==1 else [1,2,4,8])
        self.llm = LLM(model=model, dtype="float16", enforce_eager=not graph, **kwargs,
                       max_model_len=2048, max_num_seqs=batch, gpu_memory_utilization=.70,
                       num_gpu_blocks_override=blocks, block_size=64, enable_prefix_caching=True,
                       async_scheduling=False, disable_log_stats=False, generation_config="vllm")
        core = self.llm.llm_engine.engine_core.engine_core
        self.pool = core.scheduler.kv_cache_manager.block_pool
        assert len(self.pool.blocks) == blocks
        self.original = Sampler.greedy_sample
        self.mode = "plain"
        Sampler.greedy_sample = staticmethod(self.choose)

    def choose(self, logits):
        if self.mode == "plain":
            return self.original(logits)
        if len(logits) != 1:
            raise RuntimeError("serial only")
        values = logits.topk(2, dim=-1).values
        gap = values[:, 0] - values[:, 1]
        self.gaps.append(gap)
        best = self.original(logits)
        if self.mode == "early":
            return torch.where(gap > self.tau, best, SENTINEL)
        return best

    def run(self, ids, salt, mode="plain", tau=0., length=8):
        self.mode, self.tau, self.gaps = mode, tau, []
        opts = SamplingParams(temperature=0., max_tokens=length, detokenize=False,
                              stop_token_ids=[SENTINEL] if mode == "early" else [])
        out = self.llm.generate([dict(prompt_token_ids=ids, cache_salt=salt)],
                                opts, use_tqdm=False)[0]
        tokens = list(out.outputs[0].token_ids)
        gaps = torch.cat(self.gaps).tolist() if self.gaps else []
        if mode != "plain" and len(gaps) != len(tokens):
            raise RuntimeError(("sampler hook", len(gaps), tokens))
        if not all(math.isfinite(x) for x in gaps):
            raise ValueError("nonfinite")
        risk = bool(gaps and min(gaps) <= tau)
        if mode == "early" and ((SENTINEL in tokens) != risk or
                                any(g <= tau for g in gaps[:-1])):
            raise RuntimeError("sentinel collision or late stop")
        return dict(ids=tokens, hits=out.num_cached_tokens, gaps=gaps, risk=risk)


def smoke(e):
    for mode in ("plain", "late", "early"):
        print(mode, e.run([17]*132, "smoke", mode, 9999., 3), flush=True)
    print("mem", torch.cuda.memory_allocated(), flush=True)

def inputs(model):
    import stability_data as data
    from tokenizers import Tokenizer
    token = Tokenizer.from_file(str(Path(model)/"tokenizer.json"))
    os.environ["VLLM_MODEL"] = model
    data.DATA = ROOT/"build/stability"
    # Retain the original sampling protocol in a model-specific workspace.
    folder = ROOT/"build"/("inputs-"+Path(model).name)
    folder.mkdir(exist_ok=True)
    for name in ("gsm.jsonl", "dev.json"):
        (folder/name).write_bytes((data.DATA/name).read_bytes())
    data.DATA = folder
    data.prepare()
    rows = json.loads((folder/"inputs.json").read_text())
    excluded = {int(r["key"]) for r in rows if r["group"] == "gsm"}
    questions = [json.loads(line) for line in (folder/"gsm.jsonl").read_text().splitlines()]
    encode = lambda s: token.encode(s, add_special_tokens=False).ids
    demos = "Write only the final number.\n"
    for q in questions[:32]:
        num = q["answer"].split("####")[-1].strip().replace(",", "")
        new = demos+"Q: "+q["question"]+"\nA: "+num+"\n"
        if len(encode(new)) > 1600:
            break
        demos = new
    prefix = len(encode(demos))//64*64
    rest = sorted(set(range(32, len(questions))) - excluded)
    for i in random.Random(984).sample(rest, 600):
        ids = encode(demos+"Q: "+questions[i]["question"]+"\nA:")
        rows.append(dict(group="extra", key=str(i), cluster=f"gsm-{i}",
                         split="extra", prefix=prefix, ids=ids))
    assert max(len(r["ids"]) for r in rows) <= 2040
    return rows


def save(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, allow_nan=False))
    tmp.replace(path)


def timed(e, ids, key, mode, tau):
    start = time.perf_counter()
    arm = e.run(ids, key, mode, tau)
    if arm["risk"]:
        retry = e.run(ids, key+"-cold")
        assert retry["hits"] == 0
        arm["retry"] = retry["ids"]
    arm["ms"] = round(1000*(time.perf_counter()-start), 5)
    return arm

def study(model):
    rows = inputs(model)[:432]
    engine = Engine(model, 64)
    smoke(engine)
    name = Path(model).name
    report = dict(model=name, version=vllm.__version__, blocks=64, rows=[])
    rng = random.Random(48)
    tau = 0.
    path = OUT/(name+".json")
    for i, item in enumerate(rows):
        if i == 108:
            tau = fit(report["rows"])
            report["tau"] = tau
            torch.cuda.reset_peak_memory_stats()
        row = {k: item[k] for k in ("group", "key", "cluster", "split", "prefix")}
        ids, n = item["ids"], item["prefix"]
        row["tokens"] = len(ids)
        modes = ["cold", "late"] if i < 108 else ["cold", "warm", "early"]
        if i >= 108:
            modes.append("late")
        rng.shuffle(modes)
        row["order"] = modes
        for mode in modes:
            key = f"{mode}-{i}"
            if mode != "cold":
                engine.run(ids[:n]+[100], key, length=1)
            arm = timed(engine, ids, key, mode if mode in ("late","early") else "plain", tau)
            if arm["hits"] != (0 if mode == "cold" else n):
                raise ValueError((mode, i, arm["hits"], n))
            row[mode] = arm
        report["rows"].append(row)
        if i % 20 == 0 or i+1 == len(rows):
            print(name, i+1, tau, row["cold"]["ms"], flush=True)
            report["peak"] = torch.cuda.max_memory_allocated()
            save(path, report)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    study(sys.argv[1])
