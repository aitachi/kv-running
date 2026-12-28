"""CUDA/Triton 算子教学实验：正确性先于性能，所有时间均为本机实测。

在带 NVIDIA GPU 的 WSL/Linux 中运行：python3 examples/cuda_operator_lab.py
输出 results/operator_results.json；时间单位统一为毫秒，带宽为 GiB/s。
"""
import json
from pathlib import Path

import torch
import torch.nn.functional as F
import triton
import triton.language as tl
from triton.testing import do_bench

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)


@triton.jit
def vector_add_kernel(x_ptr, y_ptr, out_ptr, n_elements, BLOCK: tl.constexpr):
    """每个 program 处理 BLOCK 个元素；掩码保护数组尾部。"""
    pid = tl.program_id(axis=0)  # 当前 program 在一维 grid 中的编号。
    offsets = pid * BLOCK + tl.arange(0, BLOCK)  # 形成连续地址以利用合并访存。
    mask = offsets < n_elements  # 最后一个 program 可能越过数组末尾。
    x = tl.load(x_ptr + offsets, mask=mask)  # 只读取合法地址。
    y = tl.load(y_ptr + offsets, mask=mask)
    tl.store(out_ptr + offsets, x + y, mask=mask)  # 写回同样受掩码保护。


@triton.jit
def rmsnorm_kernel(x_ptr, w_ptr, out_ptr, n_elements, eps, BLOCK: tl.constexpr):
    """一行一个 program，在寄存器/片上资源中完成整行 RMSNorm。"""
    row = tl.program_id(axis=0)  # 每行独立，不需要跨 program 通信。
    cols = tl.arange(0, BLOCK)  # BLOCK 必须是不小于行宽的二次幂。
    mask = cols < n_elements
    x = tl.load(x_ptr + row * n_elements + cols, mask=mask, other=0.0)
    mean_square = tl.sum(x * x, axis=0) / n_elements  # 先求平方均值。
    inv_rms = tl.rsqrt(mean_square + eps)  # eps 防止零向量导致除零。
    w = tl.load(w_ptr + cols, mask=mask, other=0.0)
    tl.store(out_ptr + row * n_elements + cols, x * inv_rms * w, mask=mask)


def cuda_add(x, y, block=1024):
    """自定义 kernel 的启动封装：grid 向上取整覆盖所有元素。"""
    if (not x.is_cuda or x.device != y.device or x.dtype != y.dtype
            or x.shape != y.shape or not x.is_contiguous() or not y.is_contiguous()
            or type(block) is not int or block <= 0 or block & (block - 1)):
        raise ValueError("expected matching contiguous CUDA tensors and power-of-two block")
    if not x.numel():
        return torch.empty_like(x)
    out = torch.empty_like(x)  # 输出与输入共享 dtype 和设备。
    grid = (triton.cdiv(x.numel(), block),)
    vector_add_kernel[grid](x, y, out, x.numel(), BLOCK=block)
    return out


def cuda_rmsnorm(x, w, eps=1e-6):
    """输入 x=[rows,width]；返回同形状 RMSNorm 结果。"""
    if (x.ndim != 2 or w.shape != (x.shape[-1],) or not x.numel()
            or not x.is_cuda or x.device != w.device or x.dtype != w.dtype
            or not x.is_contiguous() or not w.is_contiguous()):
        raise ValueError("expected contiguous CUDA matrix and matching weight vector")
    out = torch.empty_like(x)
    width = x.shape[-1]
    block = triton.next_power_of_2(width)
    rmsnorm_kernel[(x.shape[0],)](x, w, out, width, eps, BLOCK=block)
    return out


def reference_rmsnorm(x, w, eps=1e-6):
    """分步参考式：求均值、倒数平方根、缩放、权重逐相乘。"""
    return x * torch.rsqrt(x.pow(2).mean(dim=-1, keepdim=True) + eps) * w


def measure(function):
    """do_bench 内含预热和 CUDA 事件计时，返回毫秒。"""
    return float(do_bench(function, warmup=25, rep=100))


def run_vector_add():
    # FP16 让每元素读写字节数明确；规模足够大以减少启动开销占比。
    n = 16 * 1024 * 1024
    x = torch.randn(n, device="cuda", dtype=torch.float16)
    y = torch.randn_like(x)
    custom = cuda_add(x, y)
    reference = x + y
    torch.testing.assert_close(custom, reference, rtol=0, atol=0)  # 加法逐位一致。
    custom_ms = measure(lambda: cuda_add(x, y))
    torch_ms = measure(lambda: x + y)
    bytes_total = 3 * n * x.element_size()  # 两次读、一次写。
    return {
        "elements": n,
        "triton_ms": custom_ms,
        "torch_ms": torch_ms,
        "triton_gib_s": bytes_total / (custom_ms * 1e-3) / 2**30,
        "torch_gib_s": bytes_total / (torch_ms * 1e-3) / 2**30,
    }


def run_rmsnorm():
    # 行宽 4096 可放入一个 4096 元素的 program；真实模型应按宽度选实现。
    x = torch.randn(4096, 4096, device="cuda", dtype=torch.float32)
    w = torch.randn(4096, device="cuda", dtype=torch.float32)
    custom = cuda_rmsnorm(x, w)
    reference = reference_rmsnorm(x, w)
    torch.testing.assert_close(custom, reference, rtol=2e-5, atol=2e-5)
    custom_ms = measure(lambda: cuda_rmsnorm(x, w))
    torch_ms = measure(lambda: reference_rmsnorm(x, w))
    return {"shape": list(x.shape), "triton_ms": custom_ms, "torch_ms": torch_ms}


def run_attention():
    # 使用因果掩码比较融合 SDPA 与显式 QK、mask、softmax、PV 分步路径。
    shape = (2, 8, 1024, 64)
    q = torch.randn(shape, device="cuda", dtype=torch.float16)
    k, v = torch.randn_like(q), torch.randn_like(q)
    mask = torch.triu(torch.ones(1024, 1024, device="cuda", dtype=torch.bool), 1)

    def naive():
        scores = q @ k.transpose(-1, -2) / 64**0.5  # 显式生成大方阵。
        scores = scores.masked_fill(mask, float("-inf"))
        return torch.softmax(scores, dim=-1) @ v  # 再读概率和 V 求加权和。

    def fused():
        # 由 PyTorch 在支持的硬件上选择融合或高效注意力后端。
        return F.scaled_dot_product_attention(q, k, v, is_causal=True)

    reference = fused()
    actual = naive()
    torch.testing.assert_close(actual, reference, rtol=2e-2, atol=2e-2)
    return {
        "shape": list(shape),
        "naive_ms": measure(naive),
        "sdpa_ms": measure(fused),
    }


def main():
    if not torch.cuda.is_available():
        raise RuntimeError("本实验需要可用的 CUDA GPU，不能用 CPU 时间冒充 GPU 时间。")
    torch.manual_seed(42)
    # 非整块尾部、非二次幂行宽及错误形状。
    x = torch.randn(3, 127, device="cuda")
    w = torch.randn(127, device="cuda")
    torch.testing.assert_close(cuda_add(x, x), x + x)
    torch.testing.assert_close(cuda_rmsnorm(x, w), reference_rmsnorm(x, w))
    for fn, args in [(cuda_add, (x, w)), (cuda_add, (x.T, x.T)), (cuda_rmsnorm, (x, w[:-1]))]:
        try:
            fn(*args)
        except ValueError:
            continue
        raise AssertionError("invalid kernel arguments accepted")
    results = {
        "seed": 42,
        "device": torch.cuda.get_device_name(0),
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "triton": triton.__version__,
        "vector_add": run_vector_add(),
        "rmsnorm": run_rmsnorm(),
        "attention": run_attention(),
    }
    torch.cuda.synchronize()  # 写结果前确保所有异步 GPU 工作完成。
    output = RESULTS / "operator_results.json"
    output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    print(f"saved: {output}")


if __name__ == "__main__":
    main()
