"""KV Cache 容量、分页碎片与分级缓存收益的可复现计算示例。"""
import json
import math
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def check_int(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f"expected integer >= {minimum}, got {value!r}")



@dataclass(frozen=True)
class ModelSpec:
    """描述影响 KV 容量的结构；heads 指 KV 头而不是 Query 头。"""
    layers: int
    kv_heads: int
    head_dim: int
    bytes_per_element: int = 2  # FP16/BF16；FP8/INT8 通常为 1。
    block_tokens: int = 16      # 每个物理页容纳的 token 数。

    def __post_init__(self):
        for value in vars(self).values():
            check_int(value)

    @property
    def bytes_per_token(self):
        # 因子 2 分别对应 K 和 V；每层、每 KV 头、每维都需存储。
        return 2 * self.layers * self.kv_heads * self.head_dim * self.bytes_per_element

    @property
    def block_bytes(self):
        return self.bytes_per_token * self.block_tokens

    def total_mib(self, tokens):
        check_int(tokens, 0)
        return tokens * self.bytes_per_token / 2**20


def paged_blocks(token_lengths, block_tokens):
    """逐请求向上取整；返回物理页数与最后一个未满页的空 token 数。"""
    check_int(block_tokens)
    token_lengths = list(token_lengths)
    for n in token_lengths:
        check_int(n, 0)
    blocks = [(n + block_tokens - 1) // block_tokens for n in token_lengths]
    unused = [b * block_tokens - n for n, b in zip(token_lengths, blocks)]
    return blocks, unused


def hierarchy_decision(saved_prefill_ms, transfer_bytes, bandwidth_gb_s, fixed_latency_ms):
    """命中下级缓存是否有收益：节省的 prefill 必须覆盖传输和固定延迟。"""
    check_int(transfer_bytes, 0)
    for value in (saved_prefill_ms, bandwidth_gb_s, fixed_latency_ms):
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError("expected finite nonnegative cost or bandwidth")
    if not bandwidth_gb_s:
        raise ValueError("bandwidth must be positive")
    transfer_ms = transfer_bytes / (bandwidth_gb_s * 1e9) * 1e3
    total_ms = transfer_ms + fixed_latency_ms
    return {
        "transfer_ms": transfer_ms,
        "total_cost_ms": total_ms,
        "saved_prefill_ms": saved_prefill_ms,
        "net_saving_ms": saved_prefill_ms - total_ms,
        "worth_using": saved_prefill_ms > total_ms,
    }


def main():
    RESULTS.mkdir(exist_ok=True)
    models = {
        "mha_7b_fp16": ModelSpec(layers=32, kv_heads=32, head_dim=128),
        "gqa_7b_fp16": ModelSpec(layers=32, kv_heads=8, head_dim=128),
        "gqa_7b_fp8": ModelSpec(layers=32, kv_heads=8, head_dim=128, bytes_per_element=1),
    }
    model_results = {}
    for name, spec in models.items():
        model_results[name] = {
            "bytes_per_token": spec.bytes_per_token,
            "mib_per_8192_tokens": spec.total_mib(8192),
            "block_bytes_16_tokens": spec.block_bytes,
        }

    lengths = [1, 15, 16, 17, 100, 4097]
    blocks, unused = paged_blocks(lengths, block_tokens=16)
    page_result = {
        "token_lengths": lengths,
        "physical_blocks": blocks,
        "unused_tokens": unused,
        "total_blocks": sum(blocks),
        "total_unused_tokens": sum(unused),
        # 碎片率按分页后保留的总 token 槽位计算。
        "unused_fraction": sum(unused) / (sum(blocks) * 16),
    }

    # 示例：命中 1 GiB CPU KV，有效传输带宽 16 GB/s，固定开销 2 ms。
    hierarchy = hierarchy_decision(
        saved_prefill_ms=120,
        transfer_bytes=2**30,
        bandwidth_gb_s=16,
        fixed_latency_ms=2,
    )
    results = {
        "models": model_results,
        "paging": page_result,
        "hierarchy_example": hierarchy,
    }
    output = RESULTS / "kv_cache_results.json"
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    print(f"saved: {output}")


if __name__ == "__main__":
    main()
