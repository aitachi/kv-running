"""Matched 7B full-draft versus first-alarm recovery on the stored B split."""

import json
import random
import time
from pathlib import Path


def evaluate(data, call, save, report):
    ref = json.loads(Path("results/dispatch/dir7.json").read_bytes())
    assert all(
        ref[k] == report[k]
        for k in ("gpu", "model", "torch", "version", "token_budget", "input_sha256")
    )
    limit = report["risk_threshold"] = ref["thresholds"][0]
    assert limit == 1 / 64
    for j in range(56, 112, 4):
        arms = ["native", "full", "early"]
        random.Random(j + 1107).shuffle(arms)
        for arm in arms:
            tag = f"stop-{arm}-{j}"
            x = data[j]
            total = x["l"] * len(x["ps"])
            prime = call(x["ps"], tag, 32, 0, total)
            batch = []
            for i in range(j + 1, j + 4):
                x = data[i]
                watch = (
                    {"limit": limit}
                    if arm == "early"
                    else "rows"
                    if arm == "full"
                    else False
                )
                draft = call(
                    x["ps"], tag, 32, x["l"] - x["s"], total, False, False, watch
                )
                tick = time.perf_counter()
                fire = (
                    draft.get("halted", False)
                    if arm == "early"
                    else arm == "full" and draft["gap"] <= limit
                )
                elapsed = (time.perf_counter() - tick) * 1000
                retry = None
                if fire:
                    tag = f"redo-{arm}-{i}"
                    retry = call(x["ps"], tag, 32, 0, total)
                batch.append({"draft": draft, "retry": retry, "check_ms": elapsed})
            save({"idx": j, "arm": arm, "prime": prime, "batch": batch})
