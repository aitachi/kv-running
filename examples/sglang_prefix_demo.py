"""使用本地 SGLang 源码的真实 RadixCache 验证前缀匹配与共享。

运行：PYTHONPATH=repos/sglang/python .venv/bin/python examples/sglang_prefix_demo.py
"""
import json
from array import array
from pathlib import Path

import torch
from sglang.srt.mem_cache.base_prefix_cache import InsertParams, MatchPrefixParams
from sglang.srt.mem_cache.radix_cache import RadixCache, RadixKey

ROOT = Path(__file__).resolve().parents[1]


def key(tokens):
    """RadixKey 使用有符号 64 位数组保存 token ID 序列。"""
    return RadixKey(array("q", tokens))


def main():
    cache = RadixCache.create_simulated(page_size=1)  # CPU 上创建真实树对象。
    # 插入第一条序列；value 是对应 token 的模拟 KV 行索引。
    cache.insert(InsertParams(
        key=key([1,2,3,4]),
        value=torch.tensor([1,2,3,4], dtype=torch.int64)))
    # 查询带有新后缀的序列，应返回已有四个前缀 token。
    first = cache.match_prefix(MatchPrefixParams(key=key([1,2,3,4,5,6])))
    assert first.device_prefix_len == 4

    # 插入另一条共享前缀的分支，再查询新增后缀。
    cache.insert(InsertParams(key=key([1,2,7,8])))
    second = cache.match_prefix(MatchPrefixParams(key=key([1,2,7,8,9])))
    assert second.device_prefix_len == 4
    total = cache.total_size()
    assert total == 6  # 共享 [1,2] 加两个独立后缀 [3,4]、[7,8]，共 6 个槽位。

    results = {
        "first_match_tokens": first.device_prefix_len,
        "second_match_tokens": second.device_prefix_len,
        "tree_total_tokens": total,
        "assertions": "passed",
    }
    output = ROOT / "results" / "sglang_demo.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
