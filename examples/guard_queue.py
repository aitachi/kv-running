"""Single-GPU admission by four-row group with deferred, width-preserving replies."""

import json
import os
import random
from collections import deque
from pathlib import Path


def slack(remaining, history, factor=1.15):
    """Guard the next non-preemptible launch using only completed draft durations."""
    if remaining is None or not history:
        return remaining
    return remaining - factor * max(x["ready"] - x["start"] for x in history[-4:])


def evaluate(data, call, save, report):
    from risk_live import serve

    offsets = [
        v / 10
        for v in json.loads(Path("results/kernel/arrivals.json").read_bytes())[:80]
    ]
    arms = os.getenv(
        "DISPATCH_ARMS", "cold,native,early,p0,p5,p20,p50,p300,p700"
    ).split(",")
    report["pool"] = int(os.getenv("DISPATCH_POOL", "134"))
    report["arms"] = arms
    report["blocks"] = int(os.getenv("DISPATCH_BLOCKS", "2"))
    report["reverse"] = bool(int(os.getenv("DISPATCH_REVERSE", "1")))
    for block in range(report["blocks"]):
        start = 20 * block
        prompts = [p for x in data[start : start + 20] for p in x["ps"]]
        order = arms.copy()
        random.Random(617 + block).shuffle(order)
        if report["reverse"]:
            order += order[::-1]
        for n, k in enumerate(order):
            label = f"pool-{block}-{n}"
            pending = deque()
            retries = []
            deadline = float(k[1:]) if k.startswith(("p", "a")) else 0

            def schedule(
                state,
                *,
                label=label,
                k=k,
                pending=pending,
                retries=retries,
                deadline=deadline,
                start=start,
            ):
                receive, reply, clock = state
                tag = None
                j = 0
                drafts = []
                while j < 20 or pending:
                    # Deadline tested only at dispatch boundaries. Running calls cannot be preempted.
                    wait = deadline - (clock() - pending[0][1]) if pending else None
                    if k.startswith("a"):
                        wait = slack(wait, drafts)
                    ready = None
                    if j < 20 and len(pending) < 4 and (wait is None or wait > 0):
                        ready = receive(4 * j, wait)
                    if ready is None:
                        assert pending
                        batch = [pending.popleft() for _ in range(min(4, len(pending)))]
                        ps = [job[2] for job in batch]
                        # Pad only with an already arrived selected prompt, never a future job.
                        ps += [ps[0]] * (4 - len(ps))
                        when = clock()
                        retry = call(ps, f"{label}-retry-{len(retries)}", 32, 0, 1280)
                        retries.append(
                            {
                                "jobs": [x[0] for x in batch],
                                "wait": [when - x[1] for x in batch],
                                "start": when,
                                "call": retry,
                            }
                        )
                        for i, item in enumerate(batch):
                            reply(item[0], retry["ids"][i])
                        continue
                    x = data[start + j]
                    assert ready == x["ps"]
                    hit = 256 if j % 4 and k != "cold" else 0
                    if not hit:
                        tag = f"{label}-draft-{j}"
                    watch = False
                    if hit and k.startswith(("p", "a")):
                        watch = "rows"
                    if hit and k == "early":
                        watch = {"limit": 1 / 64}
                    when = clock()
                    draft = call(ready, tag, 32, hit, 1280, False, False, watch)
                    d = {
                        "idx": start + j,
                        "start": when,
                        "draft": draft,
                        "ready": clock(),
                    }
                    if draft.get("halted"):
                        tag = f"{label}-early-{j}"
                        d["retry"] = call(ready, tag, 32, 0, 1280)
                    for i, p in enumerate(ready):
                        idx = j * 4 + i
                        if watch == "rows" and min(draft["row_gaps"][i]) <= 1 / 64:
                            pending.append((idx, d["ready"], p))
                        else:
                            reply(idx, d.get("retry", draft)["ids"][i])
                    drafts.append(d)
                    j += 1
                return drafts

            drafts, clients, final = serve(prompts, offsets, 4, None, schedule=schedule)
            save(
                {
                    "idx": block * len(order) + n,
                    "arm": k,
                    "block": block,
                    "clients": clients,
                    "drafts": drafts,
                    "retries": retries,
                    "final": final,
                }
            )
