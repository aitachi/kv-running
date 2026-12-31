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


def place(pending, preserve):
    """In position mode admit at most the oldest eligible job for each lane."""
    batch = []
    slots = []
    if preserve:
        for job in list(pending):
            slot = job[0] % 4
            if slot in slots:
                continue
            slots.append(slot)
            batch.append(job)
            pending.remove(job)
    else:
        batch = [pending.popleft() for _ in range(min(4, len(pending)))]
        slots = list(range(len(batch)))
    ps = [batch[0][2]] * 4
    for slot, job in zip(slots, batch, strict=True):
        ps[slot] = job[2]
    return batch, slots, ps


def geometry(data, call, save, report):
    ref = json.loads(Path(os.environ["POSITION_TRACE"]).read_bytes())
    assert all(
        ref[k] == report[k]
        for k in ("gpu", "version", "model", "torch", "input_sha256")
    )
    selected = sorted(
        {
            r["block"] * 80 + i
            for r in ref["rows"]
            if r["arm"] == "p0"
            for x in r["retries"]
            for i in x["jobs"]
        }
    )
    assert selected
    for idx in selected:
        orig = data[idx // 4]["ps"]
        perms = [0, 1, 2, 3, 4]
        random.Random(988 + idx).shuffle(perms)
        cases = {}
        for a in perms:
            prompts = orig[a:] + orig[:a] if a < 4 else [orig[idx % 4]] * 4
            cases[str(a)] = call(prompts, f"perm-{idx}-{a}", 32, 0, 1280)
        save({"idx": idx, "cases": cases})


def evaluate(data, call, save, report):
    if os.getenv("POSITION_TRACE"):
        return geometry(data, call, save, report)
    from risk_live import serve

    offsets = [
        v / 10
        for v in json.loads(Path("results/kernel/arrivals.json").read_bytes())[:80]
    ]
    arms = os.getenv(
        "DISPATCH_ARMS", "cold,native,early,p0,p5,p20,p50,p300,p700"
    ).split(",")
    report["pool"] = int(os.getenv("DISPATCH_POOL", "134"))
    limit = float(os.getenv("DISPATCH_LIMIT", "0.015625"))
    report["risk_threshold"] = limit
    protect = report["protect"] = os.getenv("DISPATCH_PROTECT") == "1"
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
            deadline = float(k[1:]) if k.startswith(("p", "a", "l")) else 0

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
                since_draft = 0
                while j < 20 or pending:
                    # Deadline tested only at dispatch boundaries. Running calls cannot be preempted.
                    wait = deadline - (clock() - pending[0][1]) if pending else None
                    if k.startswith("a"):
                        wait = slack(wait, drafts)
                    ready = None
                    full = (
                        len({item[0] % 4 for item in pending}) >= 4
                        if k.startswith("l")
                        else len(pending) >= 4
                    )
                    if protect and j % 4 and since_draft:
                        # Touch the active prefix before another full-width retry.
                        ready = receive(4 * j, None)
                    elif j < 20 and not full and (wait is None or wait > 0):
                        ready = receive(4 * j, wait)
                    if ready is None:
                        assert pending
                        batch, slots, ps = place(pending, k.startswith("l"))
                        when = clock()
                        retry = call(ps, f"{label}-retry-{len(retries)}", 32, 0, 1280)
                        since_draft += 1
                        retries.append(
                            {
                                "jobs": [x[0] for x in batch],
                                "slots": slots,
                                "wait": [when - x[1] for x in batch],
                                "start": when,
                                "call": retry,
                            }
                        )
                        for i, item in enumerate(batch):
                            reply(item[0], retry["ids"][slots[i]])
                        continue
                    since_draft = 0
                    x = data[start + j]
                    assert ready == x["ps"]
                    hit = 256 if j % 4 and k != "cold" else 0
                    if not hit:
                        tag = f"{label}-draft-{j}"
                    watch = False
                    if hit and k.startswith(("p", "a", "l")):
                        watch = "rows"
                    if hit and k == "early":
                        watch = {"limit": limit}
                    when = clock()
                    patch = False
                    if hit and k in ("od", "down", "total"):
                        patch = (
                            "lanes"
                            if k == "total"
                            else {
                                "keys": ["down"] if k == "down" else ["o", "down"],
                                "lo": 0,
                                "hi": 999,
                            }
                        )
                    draft = call(ready, tag, 32, hit, 1280, patch, False, watch)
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
                        if watch == "rows" and min(draft["row_gaps"][i]) <= limit:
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
