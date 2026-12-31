"""Calibration uses 14 complete four-turn groups, never evaluation labels."""


def calibrate(rows, head_l1):
    assert len(rows) == 56 and [r["idx"] for r in rows] == list(range(56))
    radii = []
    for j in range(0, 56, 4):
        radius = 0
        decision = 0
        for r in rows[j + 1 : j + 4]:
            for p, a, b in zip(
                r["both"]["path"], r["cold"]["ids"], r["both"]["ids"], strict=True
            ):
                # Bound both state infinity error and full directional score loss in logit units.
                radius = max(radius, max(max(t[1], 2 * t[4], t[3]) for t in p))
                if a != b:
                    decision = max(decision, p[-1][2])
        radii.append([radius, decision])
    joint = max(r[0] for r in radii)
    return {
        "calibration": radii,
        "joint": joint,
        "decision": max(r[1] for r in radii),
        "ideal_head": 2 * head_l1 * joint,
    }


def evaluate(data, call, save, report):
    import json
    import os
    import random
    from pathlib import Path

    src = json.loads(Path(os.environ["GUARD_CAL"]).read_text())
    assert (
        src["input_sha256"] == report["input_sha256"]
        and src["model"] == report["model"]
    )
    cfg = calibrate(src["rows"][:56], src["head_l1"])
    report["calibration"] = cfg
    rng = random.Random(21471)
    for g in range(14, 28):
        arms = ["native", "decision", "joint", "early"]
        rng.shuffle(arms)
        rows = [{"idx": j, "order": arms} for j in range(g * 4, g * 4 + 4)]
        for k in arms:
            tag = f"guard-{g}-{k}"
            for r in rows:
                x = data[r["idx"]]
                b = len(x["ps"])
                h = x["l"] - x["s"] if x["turn"] else 0
                full = b * x["l"]
                watch = {"limit": cfg.get(k, 0.0)} if h and k != "native" else False
                d = call(x["ps"], tag, 32, h, full, False, False, watch)
                ret = None
                if d.get("halted"):
                    tag += "r"
                    ret = call(x["ps"], tag, 32, 0, full)
                r[k] = {"draft": d, "retry": ret, "final": (ret or d)["ids"]}
        for r in rows:
            save(r)


def active(src, data):
    """Freeze gate with first 14 calibration groups. Unseen shapes must be checked."""
    rows = src["rows"][:56]
    cfg = calibrate(rows, src["head_l1"])
    on = {}
    for x, r in zip(data[:56], rows, strict=True):
        if not x["turn"]:
            continue
        b = len(x["keys"])
        h = x["l"] - x["s"]
        assert r["both"]["actual_hits"] == [h] * b
        m = on.setdefault(str(x["l"]), [False] * b)
        for i, path in enumerate(r["both"]["path"]):
            m[i] |= any(v[1] != 0 or v[4] != 0 for v in path)
    return {
        "active": on,
        "limit": cfg["decision"],
        "calibration_input": src["input_sha256"],
    }
