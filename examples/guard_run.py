"""Buffered early termination and prefix-preserving replay, isolated vLLM runner."""

import json
import random
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def cap_prefix(h):
    from vllm.v1.core.kv_cache_manager import KVCacheManager

    old = KVCacheManager.get_computed_blocks

    def capped(manager, request):
        obj = manager.coordinator
        fn = obj.find_longest_cache_hit
        obj.find_longest_cache_hit = lambda blocks, n: fn(blocks, min(h, n))
        try:
            return old(manager, request)
        finally:
            obj.find_longest_cache_hit = fn

    KVCacheManager.get_computed_blocks = capped
    try:
        yield
    finally:
        KVCacheManager.get_computed_blocks = old


def run_one(x, k, tag, call, config=None):
    ps = x["ps"]
    full = len(ps) * x["l"]
    h = x["l"] - x["s"] if x["turn"] and k != "cold" else 0
    watch = False
    if h and k == "late":
        watch = True
    if h and k in ("early", "reuse", "lane"):
        watch = (
            (False, True, False, False)
            if k == "lane" and x["l"] == 512
            else (True,) * len(ps)
        )
    if h and k in ("adaptive", "select"):
        mask = config["active"][str(x["l"])]
        if any(mask):
            watch = {"limit": config["limit"], "mask": mask}
    d = call(ps, tag, 32, h, full, "pack" if h and k == "pack" else False, False, watch)
    r = None
    if d.get("halted") or (k == "late" and h and d["gap"] == 0):
        if k in ("reuse", "lane", "select"):
            with cap_prefix(h):
                r = call(ps, tag, 32, h, full, "pack")
        else:
            tag += "r"
            r = call(ps, tag, 32, 0, full)
    return {"draft": d, "retry": r, "final": (r or d)["ids"]}, tag


def execute(study, data, call, compare, report, dest, layers, head, runner):
    def save(row):
        report["rows"].append(row)
        if row["idx"] % 4 == 3 or study != "guard":
            p = Path(dest + ".tmp")
            p.write_text(json.dumps(report, allow_nan=False))
            p.replace(dest)
            print("done", row["idx"], flush=True)

    cfg = None
    if study == "guardfresh":
        import os

        from guard_bound import active

        src = json.loads(Path(os.environ["GUARD_CAL"]).read_text())
        assert all(src[k] == report[k] for k in ("model", "gpu", "version", "torch"))
        cfg = active(src, data)
        report["mask"] = cfg
    elif study not in ("guard", "guardbi"):
        from guard_diag import diagnostics

        return diagnostics(study, data, call, compare, save, layers, head, report)
    rng = random.Random(15691)
    for g in range(len(data) // 4):
        if study == "guardbi" and g not in (0, 1, 10, 11):
            continue
        arms = (
            ["cold", "native"]
            if report["mode"] == "bi"
            else ["cold", "native", "late", "early"]
        )
        if "AWQ" in report["model"] and study != "guardbi":
            arms += ["reuse", "lane", "pack"]
        if cfg:
            arms.append("adaptive")
            if "AWQ" in report["model"]:
                arms = ["native", "cold", "late", "early", "adaptive", "select", "pack"]
                if g >= 14:
                    break
        rng.shuffle(arms)
        rows = [{"idx": j, "order": arms} for j in range(g * 4, g * 4 + 4)]
        for k in arms:
            tag = f"{k}{g}"
            for r in rows:
                j = r["idx"]
                if k == "cold":
                    tag = f"cold{j}"
                r[k], tag = run_one(data[j], k, tag, call, cfg)
        for r in rows:
            save(r)
