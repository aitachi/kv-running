"""CUDA 教学基准。按块压缩 K、按 token 压缩 V，比较显式还原与压缩页直接计算。"""
import json
from pathlib import Path

import torch
import triton
import triton.language as tl
from torch.nn.functional import scaled_dot_product_attention as sdpa
from triton.testing import do_bench


def pack(x, axis):
    scale = x.float().abs().amax(axis, keepdim=True).clamp_min(1e-8) / 127
    codes = (x / scale).round().clamp(-127, 127).to(torch.int8)
    return codes, scale


def unpack(pair):
    codes, scale = pair
    return (codes * scale).half().flatten(2, 3)


@triton.jit
def _page(Q, K, KS, V, VS, Partial, Stats, PAGES: tl.constexpr, CHANNEL: tl.constexpr):
    # 每个 program 计算一页的局部 softmax，保留最大值与分母供跨页合并。
    page = tl.program_id(0)
    d = tl.arange(0, 64)
    t = tl.arange(0, 64)
    offset = page * 4096 + t[:, None] * 64 + d[None, :]
    q = tl.load(Q + (page // PAGES) * 64 + d).to(tl.float32)
    k = tl.load(K + offset).to(tl.float32)
    ks = tl.load(KS + page * 64 + d)
    if CHANNEL:
        k = k * ks[None, :]
    else:
        k = k * ks[:, None]
    scores = tl.sum(k * q[None, :], axis=1) * 0.125
    m = tl.max(scores, axis=0)
    weight = tl.exp(scores - m)
    tl.store(Stats + page * 2, m)
    tl.store(Stats + page * 2 + 1, tl.sum(weight, axis=0))
    v = tl.load(V + offset).to(tl.float32)
    weight = weight * tl.load(VS + page * 64 + t)
    tl.store(Partial + page * 64 + d, tl.sum(v * weight[:, None], axis=0))


@triton.jit
def _merge(Partial, Stats, Out, PAGES: tl.constexpr):
    head = tl.program_id(0)
    pages = head * PAGES + tl.arange(0, PAGES)
    d = tl.arange(0, 64)
    maxima = tl.load(Stats + pages * 2)
    scales = tl.exp(maxima - tl.max(maxima, axis=0))
    denominator = tl.sum(scales * tl.load(Stats + pages * 2 + 1), axis=0)
    values = tl.load(Partial + pages[:, None] * 64 + d[None, :])
    tl.store(Out + head * 64 + d, tl.sum(values * scales[:, None], axis=0) / denominator)


def measure(q, k, v, mode):
    if mode not in ("channel", "token"):
        raise ValueError(mode)
    reference = sdpa(q, k, v)
    # [batch, head, page, token, channel]。每页独立，不依赖后续页面。
    keys = pack(k.unflatten(2, (-1, 64)), -2 if mode == "channel" else -1)
    values = pack(v.unflatten(2, (-1, 64)), -1)

    def decode():
        return sdpa(q, unpack(keys), unpack(values))

    # 仅用于下方固定的单请求、单查询、64 维、2 的幂页数实验。
    pages = k.shape[2] // 64
    if (q.shape != (1, 8, 1, 64) or k.shape != (1, 8, pages * 64, 64)
            or v.shape != k.shape or pages not in (16, 128)
            or any(not x.is_contiguous() or not x.is_cuda or x.device != q.device
                   or x.dtype != torch.float16 for x in (q, k, v))):
        raise ValueError("unsupported layout")

    def fused():
        partial = torch.empty((8 * pages, 64), device=q.device, dtype=torch.float32)
        stats = torch.empty((8 * pages, 2), device=q.device, dtype=torch.float32)
        out = torch.empty_like(q)
        _page[(8 * pages,)](q, *keys, *values, partial, stats, pages, mode == "channel")
        _merge[(8,)](partial, stats, out, pages)
        return out

    actual = decode()
    direct = fused()
    # 融合版本在 FP32 中反量化，使用独立的 FP32 注意力校验。
    def restore(pair):
        return (pair[0] * pair[1]).flatten(2, 3)

    expected = sdpa(q.float(), restore(keys), restore(values))
    torch.testing.assert_close(direct.float(), expected, atol=2e-4, rtol=2e-3)
    delta = actual.float() - reference.float()
    if not torch.isfinite(actual).all():
        raise ValueError("non-finite attention")
    return dict(mode=mode, fp16_bytes=k.nbytes + v.nbytes,
                packed_bytes=sum(x.nbytes for x in (*keys, *values)),
                relative_l2=(delta.norm() / reference.float().norm()).item(),
                max_abs=delta.abs().max().item(),
                fused_relative_l2=((direct.float()-reference.float()).norm()/reference.float().norm()).item(),
                fused_ms=do_bench(fused, return_mode="median"),
                fp16_ms=do_bench(lambda: sdpa(q, k, v), return_mode="median"),
                restore_sdpa_ms=do_bench(decode, return_mode="median"))


@torch.inference_mode()
def main():
    torch.manual_seed(42)
    zero = torch.zeros(1, 1, 1, 64, 64, device="cuda", dtype=torch.float16)
    torch.testing.assert_close(unpack(pack(zero, -2)), zero.flatten(2, 3))
    rows = []
    for seed in (42, 43, 44):
        torch.manual_seed(seed)
        for length in (1024, 8192):
            k = torch.randn(1, 8, length, 64, device="cuda", dtype=torch.float16)
            v = torch.randn_like(k)
            q = torch.randn(1, 8, 1, 64, device="cuda", dtype=torch.float16)
            for factor in (1, 16):
                scaled = k.clone()
                scaled[..., 0] *= factor
                for mode in ("token", "channel"):
                    rows.append(dict(seed=seed, length=length, factor=factor, **measure(q, scaled, v, mode)))
    output = Path(__file__).resolve().parents[1] / "results" / "kv_int8.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(dict(device=torch.cuda.get_device_name(), torch=torch.__version__,
                                      triton=triton.__version__, rows=rows), indent=2), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
