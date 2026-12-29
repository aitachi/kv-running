"""Independent Transformers eager reference. Do not run during the latency experiment."""
import json
import os
from pathlib import Path

import torch
import transformers
from transformers import AutoModelForCausalLM

ROOT = Path(os.getenv("KV_PROBE_DIR", Path(__file__).resolve().parents[1] / "results" / "ablation"))


@torch.inference_mode()
def main():
    target = json.loads((ROOT / "small.json").read_text(encoding="utf8"))["target"]
    tokens = torch.tensor([target], device="cuda")
    torch.set_float32_matmul_precision("highest")
    rows = []
    for dtype in (torch.float32, torch.float16):
        model = AutoModelForCausalLM.from_pretrained(
            os.environ["VLLM_MODEL"], local_files_only=True, dtype=dtype,
            attn_implementation="eager").eval().cuda()
        for split in (0, 64, 128, 192, 256):
            cache = None
            if split:
                cache = model.model(tokens[:, :split], use_cache=True).past_key_values
            result = model.model(tokens[:, split:], use_cache=True,
                                 past_key_values=cache, output_hidden_states=True)
            last = torch.stack([x[0, -1].float() for x in result.hidden_states])
            logits = model.lm_head(result.last_hidden_state[:, -1, :]).float()[0]
            if not split:
                full = last
                full_logits = logits
            top = logits.topk(5)
            if not torch.isfinite(logits).all():
                raise ValueError("nonfinite logits")
            rows.append(dict(dtype=str(dtype), split=split, ids=top.indices.tolist(),
                             logits=top.values.tolist(), margin=(logits[18614] - logits[3555]).item(),
                             max_logit_delta=(logits - full_logits).abs().max().item(),
                             layer_max_delta=(last - full).abs().amax(dim=-1).tolist()))
            del result, cache
        del model
    record = dict(torch=torch.__version__, transformers=transformers.__version__,
                  gpu=torch.cuda.get_device_name(), target=target, rows=rows)
    (ROOT / "reference.json").write_text(json.dumps(record, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
