"""Offline-label intervention. No serving policy can access the cold mask."""

import json
import random
from pathlib import Path


def replay(data, call, save, report):
    from risk_live import serve

    ref = json.loads(Path("results/guard/qa05.json").read_text())
    assert all(ref[k] == report[k] for k in ("model", "input_sha256", "gpu", "version"))
    ids = {(r["arm"], x["idx"]): x["final"] for r in ref["rows"] for x in r["groups"]}
    positives = {j for j in range(40) if ids["cold", j] != ids["native", j]}
    report["positive_batches"] = sorted(positives)
    offsets = [
        t / 10
        for t in json.loads(Path("results/kernel/arrivals.json").read_text())[:80]
    ]
    for block in range(2):
        start = 20 * block
        inputs = [p for x in data[start : start + 20] for p in x["ps"]]
        arms = ["native", "monitor", "gate", "oracle"]
        random.Random(780 + block).shuffle(arms)
        for i, k in enumerate(arms + arms[::-1]):
            seq = iter(range(start, start + 20))

            def dispatch(ps, k=k, seq=seq, i=i):
                j = next(seq)
                assert ps == data[j]["ps"]
                h = 256 if j % 4 else 0
                tag = f"diag-{i}-{j // 4}"
                draft = call(
                    ps, tag, 32, h, 1280, False, False, bool(h and k != "native")
                )
                retry = None
                if (
                    h
                    and k in ("gate", "oracle")
                    and draft["gap"] <= 1 / 64
                    and (k == "gate" or j in positives)
                ):
                    retry = call(ps, f"{tag}-r{j}", 32, 0, 1280)
                return {
                    "idx": j,
                    "draft": draft,
                    "retry": retry,
                    "final": (retry or draft)["ids"],
                }

            groups, clients = serve(inputs, offsets, 4, dispatch)
            save({"idx": 8 * block + i, "arm": k, "groups": groups, "clients": clients})
