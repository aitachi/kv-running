"""Replay observed row counts with real weights and identical synthetic inputs."""

import json
import sys
from pathlib import Path

import torch
from safetensors import safe_open
from torch.nn.functional import linear, pad


@torch.inference_mode()
def run(model, src, out):
    root = Path(model)
    d = json.loads(Path(src).read_text())
    recorded = {}
    for c in d["cases"]:
        hot = next(t for t in c["trials"] if t["arm"] == "hot")
        first = next((k for k, x in hot["rows"].items() if x[0]), None)
        if first not in ["o", "up", "down"]:
            continue
        recorded[first, c["b"] * c["l"], c["b"] * (c["l"] - c["prefix"])] = True
    flag = torch.backends.cuda.matmul
    prior = flag.allow_fp16_reduced_precision_reduction
    outdata = {
        "model": root.name,
        "gpu": torch.cuda.get_device_name(),
        "torch": torch.__version__,
        "prior": prior,
        "tests": [],
    }
    g = torch.Generator(device="cuda").manual_seed(92173)
    weights = {}
    for path in root.glob("*.safetensors"):
        with safe_open(path, framework="pt") as f:
            for name in list(f.keys()):
                if name.startswith("model.layers.0.") and name.endswith(
                    (
                        "o_proj.weight",
                        "down_proj.weight",
                        "gate_proj.weight",
                        "up_proj.weight",
                    )
                ):
                    weights[name.split(".")[-2]] = f.get_tensor(name).to(
                        device="cuda", dtype=torch.float16
                    )
    try:
        for op, M, n in recorded:
            w = (
                weights[op + "_proj"]
                if op != "up"
                else torch.cat((weights["gate_proj"], weights["up_proj"]))
            )
            x = torch.randn((48, w.shape[1]), device="cuda", dtype=w.dtype, generator=g)
            ref = linear(x.double(), w.double())
            baseline = linear(pad(x, (0, 0, 0, M - 48)), w)[:48].clone()
            for allow in (True, False):
                flag.allow_fp16_reduced_precision_reduction = allow
                y = linear(pad(x, (0, 0, 0, M - 48)), w)[:48].clone()
                for length in sorted({n, n + 32, n + 64, max(n, M // 2), M}):
                    a = pad(x, (0, 0, 0, length - 48))
                    result = linear(a, w)[:48].clone()
                    torch.cuda.synchronize()
                    with torch.profiler.profile(
                        activities=[
                            torch.profiler.ProfilerActivity.CPU,
                            torch.profiler.ProfilerActivity.CUDA,
                        ]
                    ) as pr:
                        repeat = linear(a, w)[:48]
                        torch.cuda.synchronize()
                    assert torch.equal(result, repeat)
                    delta = (result.double() - ref).abs()
                    outdata["tests"].append(
                        {
                            "op": op,
                            "M": M,
                            "n": n,
                            "allow": allow,
                            "rows": length,
                            "within": int((result != y).sum()),
                            "compat": int((result != baseline).sum()),
                            "elements": result.numel(),
                            "max": float(delta.max()),
                            "mean": float(delta.mean()),
                            "kernels": [
                                e.name
                                for e in pr.events()
                                if e.device_type == torch.autograd.DeviceType.CUDA
                                and "gemm" in e.name.lower()
                            ],
                        }
                    )
            flag.allow_fp16_reduced_precision_reduction = prior
    finally:
        flag.allow_fp16_reduced_precision_reduction = prior
    Path(out).write_text(json.dumps(outdata, allow_nan=False))


if __name__ == "__main__":
    run(*sys.argv[1:])
