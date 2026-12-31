"""Check suffix-only interventions and paired service outcomes across thresholds."""

import json

from .guard_dispatch import D, load, read, require, verify
from .guard_scale import trace


def components(src, prior, other=False):
    require(all(src[k] == prior[k] for k in ("gpu", "model", "torch", "version")))
    meta = load("fresh-wide") if other else read("trial-wide")
    if other:
        import gzip
        import hashlib
        from pathlib import Path

        path = Path("build/guard-verify21.gz")
        if path.exists():
            blob = gzip.decompress(path.read_bytes())
            require(hashlib.sha256(blob).hexdigest() == src["input_sha256"])
            require(
                [x["keys"] for x in json.loads(blob)]
                == [x["keys"] for x in meta["rows"][:56]]
            )
        meta["sha256"] = read("verify-meta21")["sha256"]
    else:
        require(src["input_sha256"] == prior["input_sha256"])
    require(src["input_sha256"] == meta["sha256"] and src["depth"] == 24)
    if other:
        refs = {
            (arm, r["idx"] - 56): {"hot": r[key]}
            for r in prior["rows"]
            if "hot" in r and r["idx"] >= 56
            for arm, key in (("cold", "cold"), ("native", "hot"))
        }
    else:
        refs = {(r["arm"], r["idx"]): r for r in prior["rows"]}
    widths = {
        "native": 0,
        "k": 24,
        "v": 24,
        "kv": 24,
        "front": 12,
        "back": 12,
        "adaptive": 24,
        "lanes": 96,
    }
    if "qkv" in src["interventions"]:
        widths = {"native": 0, "lanes": 96}
        for k in (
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
            require(
                src["interventions"][k] == {"keys": k.split("+"), "lo": 0, "hi": 24}
            )
            widths[k] = 24 * len(k.split("+"))
    if "o+down" in src["interventions"]:
        widths = {"native": 0, "lanes": 96}
        for k in ("qkv+up", "qkv+down", "o+up", "o+down", "down"):
            require(
                src["interventions"][k] == {"keys": k.split("+"), "lo": 0, "hi": 24}
            )
            widths[k] = 24 * len(k.split("+"))
    require([r["idx"] for r in src["rows"]] == [i for i in range(56) if i % 4])
    out = {}
    for name, n in widths.items():
        fixed = []
        added = []
        residual = []
        ms = peak = 0
        for r in src["rows"]:
            j = r["idx"]
            m = meta["rows"][j]
            b = len(m["keys"])
            require(set(r["arms"]) == set(widths))
            x = r["arms"][name]
            verify(r["prime"], b, 0)
            verify(r["cold"], b, 0)
            verify(x, b, m["l"] - m["s"])
            require(x["patches"] == x["visits"] == n)
            cold = r["cold"]["ids"]
            hot = r["arms"]["native"]["ids"]
            require(
                cold == refs["cold", j]["hot"]["ids"]
                and hot == refs["native", j]["hot"]["ids"]
            )
            for key, a, h, y in zip(m["keys"], cold, hot, x["ids"], strict=True):
                if a != h and a == y:
                    fixed.append(key)
                if a == h and a != y:
                    added.append(key)
                if a != y:
                    residual.append(key)
            ms += x["ms"]
            peak = max(peak, x["peak"])
        out[name] = {
            "fixed": fixed,
            "introduced": added,
            "errors": residual,
            "suffix_s": round(ms / 1000, 3),
            "peak": round(peak, 3),
        }
    return out


def queues(a, b):
    require(
        all(
            a[k] == b[k]
            for k in (
                "gpu",
                "model",
                "input_sha256",
                "version",
                "torch",
                "arms",
                "blocks",
                "pool",
                "reverse",
            )
        )
    )
    require(
        a["risk_threshold"] == 1 / 64
        and b["risk_threshold"] == 1 / 32
        and a["pool"] == (134 if "Smol" in a["model"] else 78)
        and a["reverse"]
        and a["blocks"] == 2
    )
    results = {}
    gates = []
    for src, name in ((a, "64"), (b, "32")):
        arms = trace(src, a, "audit")
        for k in ("cold", "native"):
            require(arms[k]["vs_default"] == arms[k]["errors"])
        flags = {}
        for r in src["rows"]:
            if r["arm"] not in ("p700", "l700"):
                continue
            jobs = sorted(i for x in r["retries"] for i in x["jobs"])
            require(flags.setdefault(r["block"], jobs) == jobs)
        ids = [i for m in read("audit")["rows"] for i in m["keys"]]
        fired = {ids[k * 80 + i] for k, js in flags.items() for i in js}
        gates.append(fired)
        bad = set(arms["native"]["errors"])
        results[name] = {
            "arms": arms,
            "selected": sorted(fired),
            "redundant": sorted(fired - bad),
            "missed": sorted(bad - fired),
        }
    require(gates[0] <= gates[1])
    return results


def protected(src, base, pool=78):
    require(src["protect"] and src["pool"] == pool and src["risk_threshold"] == 1 / 32)
    stats = trace(src, base, "audit")
    for k in ("cold", "native"):
        require(stats[k]["errors"] == stats[k]["vs_default"])
    for r in src["rows"]:
        if r["arm"] not in ("l700", "p700"):
            continue
        for j in range(1, 20):
            if j % 4:
                lo = r["drafts"][j - 1]["ready"]
                hi = r["drafts"][j]["start"]
                require(sum(lo <= v["start"] <= hi for v in r["retries"]) <= 1)
    return stats


def report():
    return {
        "wide": protected(read("wide21"), read("s32b"), 134),
        "protect": protected(read("protect21"), read("s32b")),
        "verify": components(read("verify21"), read("dir-q"), True),
        "pairs": components(read("pairs21"), read("trial")),
        "operators": components(read("operators21"), read("trial")),
        "component": components(read("components"), read("trial")),
        "service": {
            "q": queues(read("q64"), read("q32")),
            "s": queues(read("s64b"), read("s32b")),
        },
    }


if __name__ == "__main__":
    (D / "ablation21.json").write_bytes(
        (json.dumps(report(), indent=2) + "\n").encode()
    )
