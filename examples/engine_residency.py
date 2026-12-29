"""Isolated vLLM residency experiment. Separate processes for each pool size."""
from engine_live import (Engine, ROOT, OUT, SENTINEL, SamplingParams, inputs,
                         torch, Path, sys, json, random, time, save)
from engine_margin import Margin


class ResidentEngine(Engine):
    def __init__(self, model, blocks):
        super().__init__(model, blocks, graph=True)
        self.reduce = Margin(SENTINEL)
        self.hit = False
        self.dynamic = False
        self.epoch = 0
        self.lease = {}
        self.native_touch = self.pool.touch
        self.pool.touch = self.touch
        runner = self.llm.llm_engine.model_executor.driver_worker.worker.model_runner
        stores = {t.untyped_storage().data_ptr(): t.untyped_storage().nbytes()
                  for t in runner.kv_caches}
        self.kv_bytes = sum(stores.values())
        assert self.kv_bytes > 0

    def touch(self, blocks):
        self.native_touch(blocks)
        if blocks:
            self.hit = True
        if self.dynamic:
            for b in blocks:
                if not b.is_null and b.block_hash is not None:
                    self.lease[b.block_id] = (b.block_hash, self.epoch+6)

    def protect(self):
        # Promote previously hit pages before the next allocation. References,
        # hashes and the queue length must remain unchanged.
        q = self.pool.free_block_queue
        n = self.pool.get_num_free_blocks()
        for idx, (key, expiry) in list(self.lease.items()):
            b = self.pool.blocks[idx]
            if self.epoch >= expiry or b.block_hash != key:
                del self.lease[idx]
            elif b.ref_cnt == 0 and not b.is_null:
                q.remove(b)
                q.append(b)
        assert self.pool.get_num_free_blocks() == n

    def choose(self, logits):
        if self.mode == "fast" and self.hit:
            self.calls += 1
            return self.reduce(logits, self.tau, self.robust)
        return self.original(logits)

    def fast(self, ids, salt, enabled, tau, length):
        self.hit, self.calls = False, 0
        self.mode, self.tau = ("fast" if enabled else "plain"), tau
        opts = SamplingParams(temperature=0., max_tokens=length, detokenize=False,
                              stop_token_ids=[SENTINEL] if enabled else [])
        result = self.llm.generate([dict(prompt_token_ids=ids, cache_salt=salt)],
                                   opts, use_tqdm=False)[0]
        tokens = list(result.outputs[0].token_ids)
        hits = result.num_cached_tokens
        if bool(hits) != self.hit or self.calls != (len(tokens) if enabled and hits else 0):
            raise RuntimeError(("scheduler or sampler bypass", hits, self.hit, self.calls))
        return tokens, hits

    def measure(self, ids, salt, mode, tau, length):
        start = time.perf_counter()
        self.robust = mode in ("joint", "guard")
        self.dynamic = mode in ("lease", "joint", "calibrated")
        self.epoch += 1
        if self.dynamic:
            self.protect()
        tokens, hits = self.fast(ids, salt, mode in ("guard", "joint", "calibrated"), tau, length)
        retry = mode in ("guard", "joint", "calibrated") and tokens[-1] == SENTINEL
        steps = len(tokens)
        if retry:
            # A natural sentinel also forces a safe (possibly redundant) retry.
            tokens, miss = self.fast(ids, salt+"-retry-"+str(self.epoch), False, tau, length)
            assert miss == 0
        ms = (time.perf_counter()-start)*1000
        return dict(ms=round(ms, 5), hits=hits, ids=tokens, retry=retry, steps=steps)

    def clear(self):
        self.lease.clear()
        self.dynamic = False
        if not self.llm.reset_prefix_cache():
            raise RuntimeError("cache reset failed")


def episodes(data):
    # Distinct questions sharing a demonstration prefix. All competing documents
    # start with a unique token pair, then contain 766 real prompt tokens.
    hot = iter(r for r in data if r["split"] == "extra")
    distractors = iter(r for r in data if r["group"] == "squad" and r["split"] == "test")
    for i in range(16):
        count = 5 if i % 2 else 1
        seq = [next(hot)["ids"], next(hot)["ids"]]
        for _ in range(2):
            for _ in range(count):
                doc = next(distractors)["ids"]
                seq.append([700+i, 1100+len(seq)]+(doc*13)[:766])
            seq.append(next(hot)["ids"])
        yield i, seq


def run(model, blocks):
    name = Path(model).name
    raw = json.loads((OUT/(name+".json")).read_text())
    tau = raw["tau"]
    data = inputs(model)
    e = ResidentEngine(model, blocks)
    report = dict(model=name, blocks=blocks, kv_bytes=e.kv_bytes, tau=tau, episodes=[], fast=[])
    file = OUT/f"{name}-{blocks}.json"
    rng = random.Random(662)
    for _ in range(4):
        e.measure([19]*132, "init", "joint", 9999., 3)
    e.measure([19]*132, "init", "calibrated", 9999., 3)
    # Warm the actual prefill lengths before measuring, including the miss path.
    for ids in next(episodes(data))[1]:
        e.measure(ids, "warmup", "joint", tau, 1)
    e.clear()
    torch.cuda.reset_peak_memory_stats()
    for i, seq in episodes(data):
        order = ["cold", "lru", "guard", "lease", "joint"]
        rng.shuffle(order)
        record = dict(index=i, lengths=list(map(len, seq)), order=order)
        for arm in order:
            e.clear()
            salt = f"epoch-{i}-{arm}"
            record[arm] = [e.measure(x, salt+str(j) if arm == "cold" else salt, arm, tau, 1)
                           for j, x in enumerate(seq)]
        report["episodes"].append(record)
        report["peak"] = torch.cuda.max_memory_allocated()
        report["reserved"] = torch.cuda.max_memory_reserved()
        print(name, blocks, "episode", i, report["kv_bytes"], flush=True)
        save(file, report)
    if blocks == 40:
        # One sample per cluster, 36 per workload, chosen without consulting outputs.
        seen = {g: set() for g in ("squad", "gsm", "stress")}
        for item in data[108:432]:
            g = item["group"]
            if len(seen[g]) == 36 or item["cluster"] in seen[g]:
                continue
            seen[g].add(item["cluster"])
            ids, n = item["ids"], item["prefix"]
            r = dict(group=g, key=item["key"], prefix=n)
            modes = ["cold", "lru", "joint", "fixed", "calibrated"]
            rng.shuffle(modes)
            r["order"] = modes
            for mode in modes:
                salt = f"matched-{mode}-{len(report['fast'])}"
                if mode != "cold":
                    e.measure(ids[:n]+[100], salt, "lru", 0., 1)
                r[mode] = e.measure(ids, salt, "calibrated" if mode == "fixed" else mode,
                                    1/64 if mode == "fixed" else tau, 8)
                assert r[mode]["hits"] == (0 if mode == "cold" else n)
            report["fast"].append(r)
            if len(report["fast"]) % 12 == 0:
                print(name, "matched", len(report["fast"]), flush=True)
                save(file, report)
    save(file, report)
    if torch.distributed.is_initialized():
        torch.distributed.destroy_process_group()


if __name__ == "__main__":
    run(sys.argv[1], int(sys.argv[2]))
