"""Measure buffered row selection versus whole batch and early cold retries."""

import json
import random
from pathlib import Path


def replay(data, call, save):
    import torch
    from risk_live import serve

    offsets = [
        a / 10
        for a in json.loads(Path("results/kernel/arrivals.json").read_text())[:80]
    ]
    for block in range(2):
        start = 20 * block
        inputs = [p for x in data[start : start + 20] for p in x["ps"]]
        arms = ["cold", "native", "batch", "rows", "early"]
        random.Random(949 + block).shuffle(arms)
        for n, k in enumerate(arms + arms[::-1]):
            seq = iter(range(start, start + 20))

            def dispatch(ps, seq=seq, k=k, n=n):
                j = next(seq)
                assert data[j]["ps"] == ps
                tag = f"row-{n}-{j if k == 'cold' else j // 4}"
                hit = 256 if j % 4 and k != "cold" else 0
                watch = False
                if hit and k in ("batch", "rows"):
                    watch = "rows"
                if hit and k == "early":
                    watch = {"limit": 1 / 64}
                d = call(ps, tag, 32, hit, 1280, False, False, watch)
                selected = []
                if d.get("halted"):
                    selected = list(range(4))
                if watch == "rows":
                    selected = [
                        i for i, g in enumerate(d["row_gaps"]) if min(g) <= 1 / 64
                    ]
                    if selected and k == "batch":
                        selected = list(range(4))
                final = d["ids"].copy()
                r = None
                if selected:
                    r = call(
                        [ps[i] for i in selected],
                        f"retry-{n}-{j}",
                        32,
                        0,
                        320 * len(selected),
                    )
                    for i, v in zip(selected, r["ids"], strict=True):
                        final[i] = v
                return {
                    "idx": j,
                    "draft": d,
                    "retry": r,
                    "selected": selected,
                    "final": final,
                }

            torch.cuda.reset_peak_memory_stats()
            groups, clients = serve(inputs, offsets, 4, dispatch)
            save(
                {
                    "idx": block * 10 + n,
                    "arm": k,
                    "groups": groups,
                    "clients": clients,
                    "peak": torch.cuda.max_memory_allocated(),
                }
            )
