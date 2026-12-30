"""Single-stream CUDA 13 cuBLASLt harness for contiguous binary16 projections."""

import ctypes as c
import sys
from pathlib import Path

import torch

P = c.c_void_p
S = c.c_size_t
I = c.c_int
ref = c.byref


class Result(c.Structure):
    _fields_ = [
        ("algo", c.c_uint64 * 8),
        ("workspace", S),
        ("state", I),
        ("waves", c.c_float),
        ("reserved", I * 4),
    ]


def check(code):
    if code:
        raise RuntimeError(f"cuBLASLt returned status {code}")


class Search:
    def __init__(self):
        assert torch.version.cuda.split(".")[0] == "13" and c.sizeof(Result) == 96
        so = next(
            Path(sys.prefix).glob(
                "lib/python*/site-packages/nvidia/cu13/lib/libcublasLt.so.13"
            )
        )
        self.lib = c.CDLL(str(so))
        self.handle = P()
        check(self.lib.cublasLtCreate(ref(self.handle)))
        self.stream = torch.cuda.current_stream().cuda_stream
        self.scratch = torch.empty(8 * 1024**2, dtype=torch.uint8, device="cuda")
        self.plans = {}
        self.alpha = c.c_float(1)
        self.beta = c.c_float(0)

    def plan(self, n, w, bias):
        shape = (n, *w.shape, bias is not None)
        if shape not in self.plans:
            self.plans[shape] = Plan(self, shape)
        return self.plans[shape]

    def close(self):
        for plan in self.plans.values():
            plan.close()
        check(self.lib.cublasLtDestroy(self.handle))


class Plan:
    def __init__(self, ctx, shape):
        self.ctx = ctx
        l = ctx.lib
        n, out, k, b = shape
        self.shape = shape
        self.desc = P()
        check(l.cublasLtMatmulDescCreate(ref(self.desc), 68, 0))
        self.set(3, I(1))
        if b:
            self.set(7, I(4))

        def layout(rows, cols, ld):
            v = P()
            check(l.cublasLtMatrixLayoutCreate(ref(v), 2, S(rows), S(cols), S(ld)))
            return v

        self.w = layout(k, out, k)
        self.x = layout(k, n, k)
        self.y = layout(out, n, out)
        p = P()
        check(l.cublasLtMatmulPreferenceCreate(ref(p)))
        check(
            l.cublasLtMatmulPreferenceSetAttribute(
                p, 1, ref(S(ctx.scratch.numel())), S(8)
            )
        )
        count = I()
        self.options = (Result * 48)()
        check(
            l.cublasLtMatmulAlgoGetHeuristic(
                ctx.handle,
                self.desc,
                self.w,
                self.x,
                self.y,
                self.y,
                p,
                48,
                self.options,
                ref(count),
            )
        )
        self.valid = [
            i
            for i in range(count.value)
            if not self.options[i].state
            and self.options[i].workspace <= ctx.scratch.numel()
        ]
        check(l.cublasLtMatmulPreferenceDestroy(p))

    def set(self, key, obj):
        check(
            self.ctx.lib.cublasLtMatmulDescSetAttribute(
                self.desc, key, ref(obj), S(c.sizeof(obj))
            )
        )

    def extend(self, full):
        for j in full.valid:
            r = Result()
            status = self.ctx.lib.cublasLtMatmulAlgoCheck(
                self.ctx.handle,
                self.desc,
                self.w,
                self.x,
                self.y,
                self.y,
                ref(full.options[j].algo),
                ref(r),
            )
            if (
                not status
                and not r.state
                and r.workspace <= self.ctx.scratch.numel()
                and len(self.valid) < 48
            ):
                slot = next(t for t in range(48) if t not in self.valid)
                self.options[slot] = full.options[j]
                self.options[slot].workspace = r.workspace
                self.valid.append(slot)

    def launch(self, x, w, bias, i):
        n, out, k, b = self.shape
        assert (
            tuple(x.shape) == (n, k)
            and tuple(w.shape) == (out, k)
            and x.is_contiguous()
            and w.is_contiguous()
        )
        assert (
            x.is_cuda and x.device == w.device and w.dtype == x.dtype == torch.float16
        )
        ctx = self.ctx
        assert torch.cuda.current_stream().cuda_stream == ctx.stream and i in self.valid
        assert self.options[i].workspace <= ctx.scratch.numel()
        if b:
            assert (
                bias.is_contiguous()
                and bias.numel() == out
                and bias.device == x.device
                and bias.dtype == x.dtype
            )
            self.set(8, P(bias.data_ptr()))
        y = x.new_empty((n, out))
        yp = P(y.data_ptr())
        check(
            ctx.lib.cublasLtMatmul(
                ctx.handle,
                self.desc,
                ref(ctx.alpha),
                P(w.data_ptr()),
                self.w,
                P(x.data_ptr()),
                self.x,
                ref(ctx.beta),
                yp,
                self.y,
                yp,
                self.y,
                ref(self.options[i].algo),
                P(ctx.scratch.data_ptr()),
                S(ctx.scratch.numel()),
                P(ctx.stream),
            )
        )
        return y

    def close(self):
        l = self.ctx.lib
        for shape in (self.w, self.x, self.y):
            check(l.cublasLtMatrixLayoutDestroy(shape))
        check(l.cublasLtMatmulDescDestroy(self.desc))


if __name__ == "__main__":
    ctx = Search()
    for o, k, n, m, b in [
        (4608, 3584, 1280, 8192, True),
        (3584, 18944, 1024, 2048, False),
        (896, 4864, 1280, 8192, False),
    ]:
        w = torch.randn(o, k, device="cuda", dtype=torch.half) * 0.01
        bias = (
            w[0, :o].contiguous()
            if b and k >= o
            else torch.randn(o, device="cuda", dtype=w.dtype)
            if b
            else None
        )
        x = torch.randn(m, k, device="cuda", dtype=w.dtype)
        target = torch.nn.functional.linear(x, w, bias)[:n]
        p = ctx.plan(n, w, bias)
        p.extend(ctx.plan(m, w, bias))
        print(
            n,
            o,
            len(p.valid),
            int((target != torch.nn.functional.linear(x[:n], w, bias)).sum()),
            [(i, int((target != p.launch(x[:n], w, bias, i)).sum())) for i in p.valid],
            flush=True,
        )
    ctx.close()
