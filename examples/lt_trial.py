"""Runtime-sized workspace, instrumented replay and concurrent loopback."""

import json
import os
import random
from pathlib import Path

import torch


def trial(data, archive, report, issue, dest, engine):
    def save():
        p = Path(dest + ".tmp")
        p.write_text(json.dumps(report, allow_nan=False))
        p.replace(dest)

    if os.environ["KV_RUN"] == "http":
        from risk_live import serve

        wanted = [(i, r) for i, r in enumerate(data) if i >= 30 and len(r["ps"]) == 4]
        inputs = [p for _, r in wanted for p in r["ps"]]
        offsets = [
            a / 10 for a in json.loads(Path("results/kernel/arrivals.json").read_text())
        ]
        assert len(inputs) == len(offsets) == 84
        arms = ["hot", "pad", "bare", "bare", "pad", "hot"]
        if os.getenv("KV_PAIRS") == "1":
            pairs = [["hot", "bare"], ["bare", "hot"]] * 6
            random.Random(9014).shuffle(pairs)
            arms = [k for pair in pairs for k in pair]
        for repeat, k in enumerate(arms):
            it = iter(wanted)

            def execute(ps, it=it, k=k, repeat=repeat):
                idx, r = next(it)
                assert r["ps"] == ps
                h = r["l"] - r["s"]
                tag = f"http{repeat}-{idx}"
                full = 4 * r["l"]
                prime = issue([a[:h] + [100] for a in ps], tag, 0, full, k, 1)
                out = issue(ps, tag, h, full, k, 32)
                return {"idx": idx, "prime": prime, "gen": out, "final": out["ids"]}

            rows, clients = serve(inputs, offsets, 4, execute)
            report["rows"].append({"arm": k, "groups": rows, "clients": clients})
            print("http", repeat, k, clients[-1][1], flush=True)
            save()
        return

    rank = os.environ["KV_RUN"] == "rank"
    compute = engine.compute_logits
    traces = []

    def observe(h, *a, **kw):
        z = compute(h, *a, **kw)
        traces.append((h.clone(), z.clone()))
        return z

    engine.compute_logits = observe
    try:
        for i, (x, old) in enumerate(
            zip(data, [None] * len(data) if rank else archive["rows"], strict=True)
        ):
            if not rank and i < 30 and old["hot"]["ids"] == old["cold"]["ids"]:
                continue
            ps = x["ps"]
            full = len(ps) * x["l"]
            h = x["l"] - x["s"]
            tag = f"verify{i}"
            traces.clear()
            cold = issue(ps, tag + "c", 0, full, "hot", 32)
            if not rank:
                assert cold["ids"] == old["cold"]["ids"]
            ref = list(traces)
            traces.clear()
            prime = issue([a[:h] + [100] for a in ps], tag, 0, full, "bare", 1)
            traces.clear()
            out = issue(ps, tag, h, full, "bare", 32)
            assert len(ref) == len(traces) == 32
            stats = []
            for (hc, zc), (hy, zy) in zip(ref, traces, strict=True):
                dh = (hy.float() - hc.float()).abs().amax(-1)
                dz = zc.double() - zy.double()
                top, _idx = zy.double().topk(2, dim=-1)
                a = zy.argmax(-1, keepdim=True)
                loss = dz.amax(-1) - dz.gather(-1, a).flatten()
                stats.append(
                    torch.stack(
                        (dh, dz.abs().amax(-1), loss, top[:, 0] - top[:, 1]), dim=1
                    )
                )
            paths = torch.stack(stats).transpose(0, 1).tolist()
            for j, (u, v) in enumerate(zip(cold["ids"], out["ids"])):
                paths[j] = paths[j][
                    : next((t + 1 for t, (l, r) in enumerate(zip(u, v)) if l != r), 32)
                ]
            report["rows"].append(
                {"idx": i, "cold": cold, "prime": prime, "bare": out, "paths": paths}
            )
            if rank:
                traces.clear()
                issue([a[:h] + [100] for a in ps], tag + "h", 0, full, "hot", 1)
                traces.clear()
                hot = issue(ps, tag + "h", h, full, "hot", 32)
                report["rows"][-1].update(keys=x["keys"], l=x["l"], s=x["s"], hot=hot)
                if i == 118:
                    report["threshold"] = max(
                        max(t[:3])
                        for r in report["rows"]
                        for path in r["paths"]
                        for t in path
                    )
            if not rank or i % 10 == 9 or i == 178:
                save()
            print("done", i, max(t[0] for lane in paths for t in lane), flush=True)
            del ref, stats
    finally:
        engine.compute_logits = compute
