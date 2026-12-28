"""仅模拟完整 KV 块的驻留和连续命中，不分配张量或预测延迟。"""
import json
from collections import OrderedDict
from pathlib import Path
from random import Random


class PrefixCache:
    """键包含完整祖先路径。叶子才能驱逐，当前请求的路径在处理期间锁定。"""

    def __init__(self, capacity, block=16, policy="lru"):
        if any(type(x) is not int or x < 1 for x in (capacity, block)):
            raise ValueError("positive integer capacity and block size required")
        if policy not in ("lru", "protected", "aging"):
            raise ValueError(policy)
        self.capacity = capacity
        self.block = block
        self.limit = capacity * 3 // 4 if policy != "lru" else 0
        self.aging = policy == "aging"
        self.clock = 0
        self.protected = OrderedDict()
        self.children = OrderedDict()
        self.evictions = 0

    def access(self, tokens, namespace="default"):
        # 至少保留最后一个 token 计算 logits，尾部完整块仍可供更长请求复用。
        n = len(tokens)
        if n == 0 or not isinstance(namespace, str) or not namespace:
            raise ValueError("nonempty prompt and namespace required")
        self.clock += 1
        # 连续 8 次其他请求没有命中时撤销保护，块仍按普通 LRU 排队。
        while self.aging and self.protected and next(iter(self.protected.values())) < self.clock - 8:
            self.protected.popitem(last=False)
        path = (namespace,)
        pinned = set()
        hits = 0
        for end in range(self.block, min(n, self.capacity * self.block) + 1, self.block):
            parent = path
            path += (tuple(tokens[end-self.block:end]),)
            pinned.add(path)
            if path in self.children:
                self.children.move_to_end(path)
                if end < n:
                    hits += self.block
                    if self.limit:
                        self.protected[path] = self.clock
                        self.protected.move_to_end(path)
                        if len(self.protected) > self.limit:
                            self.protected.popitem(last=False)
                continue

            if len(self.children) == self.capacity:
                leaves = [k for k, count in self.children.items() if not count and k not in pinned]
                victim = next((k for k in leaves if k not in self.protected), leaves[0])
                self.protected.pop(victim, None)
                del self.children[victim]
                if len(victim) > 2:
                    self.children[victim[:-1]] -= 1
                self.evictions += 1
            self.children[path] = 0
            if parent in self.children:
                self.children[parent] += 1
        return hits


def workload(kind, seed):
    rng = Random(seed)
    for i in range(480):
        if kind == "scan":
            doc = rng.randrange(4) if i % 4 else 1000 + i
        elif kind == "pairs":
            doc = i // 2
        elif kind == "shift":
            doc = 6 * (i // 60) + rng.randrange(6)
        elif kind == "cycle":
            doc = i % 8
        else:
            raise ValueError(kind)
        yield [0] * 16 + [doc + 1] * 112 + [i]


def replay(prompts, capacity, policy):
    cache = PrefixCache(capacity, policy=policy)
    total = hits = 0
    misses = []
    for tokens in prompts:
        reused = cache.access(tokens)
        total += len(tokens)
        hits += reused
        misses.append(len(tokens) - reused)
    if not misses:
        raise ValueError("empty trace")
    return dict(requests=len(misses), tokens=total, hits=hits, hit_rate=hits / total,
                evictions=cache.evictions, p95_uncached=sorted(misses)[(95 * len(misses)-1)//100])


def experiment():
    return [dict(workload=kind, capacity=capacity, policy=policy, seed=seed,
                 **replay(workload(kind, seed), capacity, policy))
            for kind in ("scan", "shift", "cycle", "pairs")
            for capacity in (24, 40, 64) for policy in ("lru", "protected", "aging")
            for seed in range(5)]


if __name__ == "__main__":
    output = Path(__file__).resolve().parents[1] / "results" / "prefix_policy.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(experiment(), indent=2), encoding="utf-8")
    print(output)
