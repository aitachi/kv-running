"""Cold interventions on previously selected rows. Isolate width, position and peers."""

import json
import random
from pathlib import Path


def evaluate(data, call, save, report):
    src = json.loads(Path("results/rowtest/http.json").read_bytes())
    assert all(
        src[k] == report[k]
        for k in ("gpu", "version", "model", "input_sha256", "torch")
    )
    targets = {
        x["idx"]: x["selected"]
        for r in src["rows"]
        if r["arm"] == "rows"
        for x in r["groups"]
        if x["selected"]
    }
    rng = random.Random(779)
    for j, sel in sorted(targets.items()):
        ps = data[j]["ps"]
        # Rotate the full batch and replace only the unselected companions.
        filler = data[j - j % 4]["ps"]
        plans = {
            "original": ps,
            "compact": [ps[i] for i in sel],
            "rotate": ps[1:] + ps[:1],
            "replace": [p if i in sel else filler[i] for i, p in enumerate(ps)],
        }
        order = list(plans)
        rng.shuffle(order)
        row = {"idx": j, "selected": sel, "order": order}
        for k in order:
            row[k] = call(plans[k], f"width-{j}-{k}", 32, 0, 320 * len(plans[k]))
        save(row)


def pack(data, call, save, report):
    src = json.loads(Path("results/rowtest/width.json").read_bytes())
    assert all(
        src[k] == report[k]
        for k in ("gpu", "version", "model", "input_sha256", "torch")
    )
    jobs = [(r["idx"], i) for r in src["rows"] for i in r["selected"]]
    for n in range(4):
        order = jobs.copy()
        if n == 1:
            order.reverse()
        if n >= 2:
            random.Random(435 + n).shuffle(order)
        for a in range(0, len(order), 4):
            batch = order[a : a + 4]
            ps = [data[j]["ps"][i] for j, i in batch]
            ps.extend(data[0]["ps"][len(ps) :])
            out = call(ps, f"packed-{n}-{a}", 32, 0, 1280)
            save(
                {
                    "idx": n * ((len(order) + 3) // 4) + a // 4,
                    "pass": n,
                    "jobs": batch,
                    "call": out,
                }
            )
