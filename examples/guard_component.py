"""Dense suffix-only geometry intervention. No cold labels in arm selection."""

import os
import random

from guard_run import cap_prefix


def evaluate(data, call, save, layers, report):
    depth = report["depth"] = len(layers)
    mid = depth // 2
    arms = {
        "native": False,
        "k": ("k", 0, depth),
        "v": ("v", 0, depth),
        "kv": ("kv", 0, depth),
        "front": ("kv", 0, mid),
        "back": ("kv", mid, depth),
        "adaptive": ("adaptive", 0, depth),
        "lanes": "lanes",
    }
    if os.getenv("COMPONENT_OP") == "1":
        arms = {"native": False, "lanes": "lanes"}
        for key in (
            "qkv",
            "o",
            "up",
            "down",
            "qkv+o",
            "up+down",
            "qkv+up+down",
            "o+up+down",
            "qkv+o+up",
            "qkv+o+down",
        ):
            arms[key] = {"keys": key.split("+"), "lo": 0, "hi": depth}
    if os.getenv("COMPONENT_OP") == "2":
        arms = {"native": False, "lanes": "lanes"}
        for key in ("qkv+up", "qkv+down", "o+up", "o+down", "down"):
            arms[key] = {"keys": key.split("+"), "lo": 0, "hi": depth}
    if os.getenv("COMPONENT_OP") == "3":
        assert report["token_budget"] == 4096 and depth == 28 and len(data) == 112
        arms = {"native": False, "lanes": "lanes"}
        for key in ("o", "down", "o+down"):
            arms[key] = {"keys": key.split("+"), "lo": 0, "hi": depth}
        arms["pad64"] = dict(arms["o+down"], extra=64)
    report["interventions"] = arms
    for j, x in enumerate(data):
        if os.getenv("COMPONENT_OP") == "3" and j < 56:
            continue
        if j % 4 == 0:
            continue
        tag = f"component-{j}"
        full = x["l"] * len(x["ps"])
        hit = x["l"] - x["s"]
        cold = call(x["ps"], f"cold-{j}", 32, 0, full)
        prime = call(data[j - j % 4]["ps"], tag, 32, 0, full)
        order = list(arms)
        random.Random(11072 + j).shuffle(order)
        result = {}
        for name in order:
            with cap_prefix(hit):
                result[name] = call(x["ps"], tag, 32, hit, full, arms[name])
        save({"idx": j, "prime": prime, "cold": cold, "arms": result})
