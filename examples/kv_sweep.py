"""Independent test vectors across real FP16 projections, outside the vLLM runtime."""

import json
import sys
from pathlib import Path

import torch
from safetensors import safe_open
from torch.nn.functional import linear, pad


@torch.inference_mode()
def run(model, src, out):
    root = Path(model)
    spec = json.loads(Path(src).read_text())
    cfg = json.loads((root / "config.json").read_text())
    assert root.name == spec["model"]
    keys = {
        "o": ["self_attn.o_proj"],
        "down": ["mlp.down_proj"],
        "up": ["mlp.gate_proj", "mlp.up_proj"],
        "qkv": ["self_attn." + c + "_proj" for c in "qkv"],
    }
    files = {}
    for file in root.glob("*.safetensors"):
        with safe_open(file, framework="pt") as f:
            for k in f.keys():  # noqa: SIM118 - safetensors handle
                files[k] = file

    def load(name):
        with safe_open(files[name], framework="pt") as f:
            return f.get_tensor(name).to(device="cuda", dtype=torch.float16)

    g = torch.Generator(device="cuda").manual_seed(921)
    rows = []
    kernels = []
    for i in range(cfg["num_hidden_layers"]):
        for key, names in keys.items():
            paths = [f"model.layers.{i}." + k for k in names]
            weight = torch.cat([load(k + ".weight") for k in paths])
            bias = (
                torch.cat([load(k + ".bias") for k in paths])
                if paths[0] + ".bias" in files
                else None
            )
            x = torch.randn(
                (48, weight.shape[1]), generator=g, device="cuda", dtype=weight.dtype
            )
            cache = {}

            def call(n, cache=cache, x=x, weight=weight, bias=bias):
                if n not in cache:
                    inputs = pad(x, (0, 0, 0, n - len(x)))
                    cache[n] = linear(inputs, weight, bias)[: len(x)].clone()
                return cache[n]

            for code, plan in spec["plans"].items():
                full, n = map(int, code.split("/"))
                chosen = plan[key]["chosen"]
                ref = call(full)
                row = {"layer": i, "op": key, "shape": code, "size": ref.numel()}
                for label, m in [
                    ("base", n),
                    ("blind", min(full, n + 64)),
                    ("adaptive", chosen),
                ]:
                    diff = (ref - call(m)).abs()
                    row[label] = [int(torch.count_nonzero(diff)), float(diff.max())]
                rows.append(row)
            if i == 0:
                for n in (384, 1024, 1056, 1536, 2048, 4096):
                    data = pad(x, (0, 0, 0, n - len(x)))
                    linear(data, weight, bias)
                    torch.cuda.synchronize()
                    try:
                        with torch.profiler.profile(
                            activities=[
                                torch.profiler.ProfilerActivity.CPU,
                                torch.profiler.ProfilerActivity.CUDA,
                            ]
                        ) as prof:
                            linear(data, weight, bias)
                            torch.cuda.synchronize()
                        kernels.append(
                            [
                                key,
                                n,
                                [
                                    e.name
                                    for e in prof.events()
                                    if e.device_type == torch.autograd.DeviceType.CUDA
                                ],
                            ]
                        )
                    except RuntimeError as e:
                        kernels.append([key, n, [type(e).__name__]])
        print("layer", i, flush=True)
    Path(out).write_text(
        json.dumps(
            {
                "model": root.name,
                "gpu": torch.cuda.get_device_name(),
                "torch": torch.__version__,
                "cuda": torch.version.cuda,
                "rows": rows,
                "kernels": kernels,
            },
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    run(*sys.argv[1:])
