"""Paired batch-level analysis. No independent-token inference."""

import json
import random
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "results"
OUT = ROOT / "operator"


def read(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf8"))


def check(x):
    if not x:
        raise ValueError("Unmatched experiment or incomplete data")


def ci(pairs, ratio=False):
    def stat(a):
        x, y = map(sum, zip(*a))
        return 100 * (x / y - 1) if ratio else 100 * x / y

    r = random.Random(12556)
    samples = sorted(stat(r.choices(pairs, k=len(pairs))) for _ in range(4000))
    return [round(v, 3) for v in (stat(pairs), samples[99], samples[3899])]


def sign_test(deltas):
    n = sum(x != 0 for x in deltas)
    k = min(sum(x > 0 for x in deltas), sum(x < 0 for x in deltas))
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2**n)


def summarize(model):
    d, bi = [read(f"operator/{model}-{name}") for name in ("std", "bi")]
    check(all(d[k] == bi[k] for k in ("model", "version", "gpu")))
    check(d["mode"] == "std" and bi["mode"] == "bi" and not bi["plans"])
    for address, options in d["plans"].items():
        full, n = map(int, address.split("/"))
        check(set(options) == {"qkv", "o", "up", "down"})
        for z in options.values():
            scores = {int(k): v for k, v in z["scores"].items()}
            check(
                set(scores)
                == {min(full, n + add) for add in (0, 32, 64, 128, 256, 512)}
            )
            check(z["chosen"] == min(scores, key=lambda k: (scores[k], k)))
    a, b = d["batches"], bi["batches"]
    keys = [k for x in a for k in x["keys"]]
    check(len(a) == len(b) == 40 and len(keys) == len(set(keys)) == 128)
    controls = {"cold", "hot", "adaptive", "first", "suffix", "blind"}
    grid = [
        (4, 512, 256),
        (4, 2048, 320),
        (4, 4096, 384),
        (2, 6144 if model == "smol" else 8192, 256),
        (2, 2048, 192),
    ]
    for i, (x, y) in enumerate(zip(a, b)):
        check(all(x[k] == y[k] for k in ("l", "s", "keys", "b")))
        check((x["b"], x["l"], x["s"]) == grid[i // 8])
        for z, policies in [(x, controls), (y, {"cold", "hot"})]:
            check(set(z["order"]) == policies and len(z["order"]) == len(policies))
            for k in policies:
                v = z[k]
                check(v["hit"] == (0 if k == "cold" else x["l"] - x["s"]))
                check(
                    v["ms"] > 0
                    and v["mib"] > 0
                    and len(v["ids"]) == x["b"] == len(x["keys"])
                    and all(len(ids) == 32 for ids in v["ids"])
                )
                check(
                    (k == "cold" and v["prime"] is None)
                    or (k != "cold" and v["prime"]["hit"] == 0 and v["prime"]["ms"] > 0)
                )
        x["bi_hot"], x["bi_cold"] = y["hot"], y["cold"]
    result = {
        "profile_ms": d["profile_ms"],
        "within_bi": sum(
            u != v for x in b for u, v in zip(x["cold"]["ids"], x["hot"]["ids"])
        ),
    }
    for name in sorted(controls | {"bi_hot", "bi_cold"}):
        fixed = []
        induced = []
        bad = []
        changes = []
        for x in a:
            net = 0
            for key, ref, base, cur in zip(
                x["keys"], x["cold"]["ids"], x["hot"]["ids"], x[name]["ids"]
            ):
                if ref != cur:
                    bad.append(key)
                if ref != base and ref == cur:
                    fixed.append(key)
                    net -= 1
                if ref == base and ref != cur:
                    induced.append(key)
                    net += 1
            changes.append(net)
        result[name] = {
            "bad": bad,
            "fixed": fixed,
            "induced": induced,
            "delta_pp": ci([(v, x["b"]) for v, x in zip(changes, a)]),
            "sign_p": sign_test(changes),
            "ms": round(sum(x[name]["ms"] for x in a), 2),
            "time_pct": ci([(x[name]["ms"], x["hot"]["ms"]) for x in a], True),
            "prime_ms": round(sum((x[name]["prime"] or {}).get("ms", 0) for x in a), 2),
            "peak_mib": round(max(x[name]["mib"] for x in a), 2),
            "patched": sum(x[name]["patched"] > 0 for x in a),
            "by_grid": [
                sum(k in bad for x in a[i : i + 8] for k in x["keys"])
                for i in range(0, 40, 8)
            ],
        }
    return result


def operator():
    d = read("operator/op")["cases"]
    orig = read("probe/probe")["cases"]
    check(len(d) == len(orig) == 2)
    out = []
    for c, y in zip(d, orig):
        j = c["lane"]
        check(all(c[k] == y[k] for k in ("b", "l", "prefix", "lane")))
        arms = {}
        for name in ("cold", "hot", "repair", "inject", "sham", "page", "half", "full"):
            x, z = [r for r in c["trials"] if r["arm"] == name]
            check(
                x["ids"] == z["ids"]
                and x["rows"] == z["rows"]
                and (x["rep"], z["rep"]) == (0, 1)
            )
            if name == "cold":
                check(x["ids"] == y["cold"])
            if name == "hot":
                check(
                    x["ids"] == next(t["ids"] for t in y["trials"] if t["arm"] == "hot")
                )
            arms[name] = {
                "first": next((k for k, v in x["rows"].items() if v[0]), None),
                "flip": next(
                    (
                        i
                        for i, (t, u) in enumerate(zip(x["ids"][j], y["cold"][j]), 1)
                        if t != u
                    ),
                    0,
                ),
                "rows": x["rows"],
            }
        out.append(arms)
    return out


def transfer(model):
    raw = read(f"operator/{model}-sweep")
    d = read(f"operator/{model}-std")
    check(raw["gpu"] == d["gpu"] and raw["model"] == d["model"])
    rows = raw["rows"]
    expected = {
        (i, k, code)
        for i in range({"7b": 28, "q05": 24, "smol": 30}[model])
        for code in d["plans"]
        for k in d["plans"][code]
    }
    check(
        len(rows) == len(expected)
        and expected == {(v["layer"], v["op"], v["shape"]) for v in rows}
    )
    for r in rows:
        for k in ("base", "adaptive", "blind"):
            check(0 <= r[k][0] <= r["size"] and (r[k][1] > 0) == (r[k][0] > 0))
        if d["plans"][r["shape"]][r["op"]]["chosen"] == int(r["shape"].split("/")[1]):
            check(r["base"] == r["adaptive"])
    return {
        k: {
            "total": len(rows),
            "diff": sum(r[k][0] > 0 for r in rows),
            "elements": sum(r[k][0] for r in rows),
            "max": max(r[k][1] for r in rows),
            "size": sum(r["size"] for r in rows),
        }
        for k in ("base", "adaptive", "blind")
    }


def small(model):
    d = read(f"operator/{model}-op")
    batches = read(f"operator/{model}-std")["batches"]
    result = []
    for c in d["cases"]:
        batch = batches[c["start"]]
        j = c["lane"]
        ref = batch["cold"]["ids"][j]
        row = {"key": batch["keys"][j], "match": True, "arms": {}}
        for arm in dict.fromkeys(t["arm"] for t in c["trials"]):
            a, b = [t for t in c["trials"] if t["arm"] == arm]
            check(
                a["ids"] == b["ids"]
                and a["rows"] == b["rows"]
                and (a["rep"], b["rep"]) == (0, 1)
            )
            if arm in ("cold", "hot"):
                row["match"] &= a["ids"] == batch[arm]["ids"]
            row["arms"][arm] = {
                "first": next((k for k, v in a["rows"].items() if v[0]), None),
                "flip": next(
                    (i for i, (u, v) in enumerate(zip(ref, a["ids"][j]), 1) if u != v),
                    0,
                ),
            }
        result.append(row)
    check(len(result) > 0)
    return result


def precision(m):
    d = read("operator/" + m + "-precision")
    check(d["prior"] and d["tests"])
    summary = []
    for r in d["tests"]:
        check(
            0 <= r["mean"] <= r["max"]
            and 0 <= r["within"] <= r["elements"]
            and 0 <= r["compat"] <= r["elements"]
        )
        if r["rows"] == r["M"]:
            check(r["within"] == 0)
        if r["allow"]:
            check(r["within"] == r["compat"])
        if r["rows"] == r["n"]:
            summary.append({k: v for k, v in r.items() if k != "kernels"})
    return summary


def analyze():
    return {
        "operator": operator(),
        "precision": {m: precision(m) for m in ("7b", "q05", "smol")},
        "transfer": {m: transfer(m) for m in ("q05", "smol", "7b")},
        "small": {m: small(m) for m in ("q05", "smol", "7b")},
        "grid": {k: summarize(k) for k in ("q05", "smol", "7b")},
    }


if __name__ == "__main__":
    (OUT / "summary.json").write_text(
        json.dumps(analyze(), indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
