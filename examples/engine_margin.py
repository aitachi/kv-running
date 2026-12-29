"""Two reductions for serial greedy decoding. No vocabulary-sized host transfer."""
import torch
import triton
import triton.language as tl


@triton.jit
def _tiles(x, maxima, runners, indices, N: tl.constexpr, W: tl.constexpr):
    pid = tl.program_id(0)
    pos = pid * W + tl.arange(0, W)
    z = tl.load(x+pos, pos < N, other=-float("inf")).to(tl.float32)
    m, loc = tl.max(z, axis=0, return_indices=True)
    idx = pid*W+loc
    second = tl.max(tl.where(pos != idx, z, -float("inf")), axis=0)
    tl.store(maxima+pid, m)
    tl.store(runners+pid, second)
    tl.store(indices+pid, idx)


@triton.jit
def _merge(maxima, runners, indices, out, tau, stop: tl.constexpr,
           count: tl.constexpr, R: tl.constexpr, robust: tl.constexpr):
    ids = tl.arange(0, R)
    a = tl.load(maxima+ids, ids < count, other=-float("inf"))
    b = tl.load(runners+ids, ids < count, other=-float("inf"))
    m, loc = tl.max(a, axis=0, return_indices=True)
    second = tl.max(tl.where(ids == loc, b, a), axis=0)
    winner = tl.load(indices+loc)
    # Conservative radius: 1/2046 exceeds u/(1-u) for FP16 u=2^-11.
    threshold = tau
    if robust:
        threshold = tl.maximum(tau, (tl.abs(m)+tl.abs(second))/2046.0 + 5.96046448e-8)
    tl.store(out, tl.where(m-second > threshold, winner, stop))


class Margin:
    """Scratch space for one request, one CUDA stream, no concurrent calls."""
    def __init__(self, sentinel):
        self.sentinel = sentinel
        self.buf = {}

    def __call__(self, x, tau, robust=False):
        assert x.ndim == 2 and len(x) == 1 and x.is_contiguous() and x.is_cuda
        n = x.numel()
        tile = 1024
        count = triton.cdiv(n, tile)
        if n not in self.buf:
            self.buf[n] = (torch.empty(count, device=x.device, dtype=torch.float32),
                           torch.empty(count, device=x.device, dtype=torch.float32),
                           torch.empty(count, device=x.device, dtype=torch.int32))
        a, b, i = self.buf[n]
        out = torch.empty(1, dtype=torch.int64, device=x.device)
        _tiles[(count,)](x, a, b, i, n, tile)
        _merge[(1,)](a, b, i, out, float(tau), self.sentinel, count,
                     triton.next_power_of_2(count), robust)
        return out

    def verify(self):
        gen = torch.Generator(device="cuda").manual_seed(938)
        checks = 0
        for size in (49152, 151936, 49997):
            for dtype in (torch.float16, torch.float32):
                for case in range(16):
                    logits = torch.randn((1, size), device="cuda", dtype=dtype, generator=gen)
                    if case < 8:
                        logits[0, 0] = 10.
                        logits[0, (1, 1024, size-1, 17)[case%4]] = 10.-(case//4)/64
                    for tau in (0., 1/64, 1/8):
                        values, indices = logits.float().topk(2)
                        gap = values[0, 0]-values[0, 1]
                        for robust in (False, True):
                            floor = values.abs().sum().item()/2046 + 2**-24 if robust else 0.
                            ref = indices[0, 0].item() if gap > max(tau, floor) else self.sentinel
                            if self(logits, tau, robust).item() != ref:
                                raise ArithmeticError("GPU margin mismatch")
                            checks += 1
        return checks


if __name__ == "__main__":
    print(Margin(40017).verify())
