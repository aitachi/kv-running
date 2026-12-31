"""Verify transfer of dense projection replay to quantized inference and live service."""

import json

from .guard_dispatch import D, paired, read, require, verify
from .guard_scale import trace


def transfer(src, base):
    require(
        all(
            src[k] == base[k]
            for k in (
                "input_sha256",
                "model",
                "gpu",
                "torch",
                "version",
                "token_budget",
            )
        )
    )
    meta = read("reduced")
    require(
        src["input_sha256"] == meta["sha256"]
        and src["depth"] == 28
        and src["token_budget"] == 4096
    )
    orig = {r["idx"]: r for r in base["rows"] if "hot" in r}
    require([r["idx"] for r in src["rows"]] == [j for j in range(56, 112) if j % 4])
    result = {}
    counts = {"native": 0, "o": 28, "down": 28, "o+down": 56, "lanes": 112, "pad64": 56}
    require(src["interventions"]["pad64"]["extra"] == 64)
    for k, n in counts.items():
        times = [0.0] * 14
        peak = 0
        fixed = []
        added = []
        wrong = []
        lengths = {}
        for r in src["rows"]:
            j = r["idx"]
            x = meta["rows"][j]
            b = len(x["keys"])
            require(set(r["arms"]) == set(counts))
            verify(r["prime"], b, 0)
            verify(r["cold"], b, 0)
            c = r["cold"]["ids"]
            h = r["arms"]["native"]["ids"]
            require(c == orig[j]["cold"]["ids"] and h == orig[j]["hot"]["ids"])
            arm = r["arms"][k]
            verify(arm, b, x["l"] - x["s"])
            require(arm["patches"] == arm["visits"] == n)
            times[(j - 56) // 4] += arm["ms"]
            peak = max(peak, arm["peak"])
            bucket = lengths.setdefault(str(x["l"]), {"n": 0, "errors": 0, "ms": 0.0})
            bucket["ms"] += arm["ms"]
            for key, a, y, z in zip(x["keys"], c, h, arm["ids"], strict=True):
                bucket["n"] += 1
                if a != y and a == z:
                    fixed.append(key)
                if a == y and a != z:
                    added.append(key)
                if a != z:
                    wrong.append(key)
                    bucket["errors"] += 1
        result[k] = {
            "group_ms": times,
            "lengths": lengths,
            "fixed": fixed,
            "introduced": added,
            "errors": wrong,
            "peak": round(peak, 3),
            "seconds": round(sum(times) / 1000, 3),
        }
    for arm in result.values():
        for b in ("native", "lanes"):
            arm["vs_" + b] = paired(arm["group_ms"], result[b]["group_ms"])
    return result


def serving(src):
    require(
        src["pool"] == 78
        and src["reverse"]
        and src["protect"]
        and src["risk_threshold"] == 1 / 64
        and src["blocks"] == 2
    )
    require(
        src["arms"]
        == ["cold", "native", "early", "p700", "l700", "down", "od", "total"]
    )
    data = trace(src, src, "serve22")
    for r in src["rows"]:
        if r["arm"] in ("p700", "l700"):
            for j in range(1, 20):
                if j % 4:
                    lo, hi = r["drafts"][j - 1]["ready"], r["drafts"][j]["start"]
                    require(sum(lo <= v["start"] <= hi for v in r["retries"]) <= 1)
    for a in data.values():
        a["fixed"] = sorted(set(data["native"]["errors"]) - set(a["errors"]))
        a["overhead_pct"] = round(100 * (a["p95"] / data["native"]["p95"] - 1), 2)
    return data


def report():
    return {
        "awq": transfer(read("od7"), read("dir7")),
        "service": {k: serving(read("serve22-" + k)) for k in ("q", "s")},
    }


if __name__ == "__main__":
    (D / "transfer22.json").write_bytes(
        (json.dumps(report(), indent=2) + "\n").encode()
    )
