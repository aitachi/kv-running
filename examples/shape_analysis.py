"""Reconstruct both papers from raw outputs. Standard library only."""

import json
import math
from collections import Counter
from pathlib import Path
from statistics import mean

if __package__:
    from .engine_analysis import MODELS, check, interval, load
    from .shape_plan import plan
    from .shape_queue import dispatch, jobs, windows
else:
    from engine_analysis import MODELS, check, interval, load
    from shape_plan import plan
    from shape_queue import dispatch, jobs, windows

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "results" / "shape"
SINGLE = ("full", "subset", "slot", "aligned", "bucket")
QUEUE = ("full", "subset", "tight", "half", "pack", "lane")
LARGE = ("full", "subset", "slot", "reverse", "half", "pack", "fit", "slim")
MIB = 2**20


def read(name):
    return json.loads((DATA / (name + ".json")).read_text(encoding="utf8"))


def compare(pairs):
    a = math.fsum(t[2] for t in pairs)
    b = math.fsum(t[3] for t in pairs)
    ci = interval(pairs)
    return {
        "full_ms": round(a, 3),
        "ms": round(b, 3),
        "speed": round(a / b, 4),
        "delta": round(100 * (b / a - 1), 3),
        "ci": ci,
    }


def mismatch(y, ref):
    check(y and ref, "empty response")
    return next(
        (i + 1 for i, (a, b) in enumerate(zip(y, ref)) if a != b),
        min(len(y), len(ref)) + 1 if len(y) != len(ref) else 0,
    )


def local(model, packed):
    src = load(model, "-batch")["batches"]
    repeats = 3 if packed else 2
    arms = QUEUE if packed else SINGLE
    raw = read(model + ("-queue" if packed else ""))
    check(raw["model"] == model, "model")
    desired = dict(windows(src, 8 if packed else 1))
    expected = {(i, j) for i in range(repeats) for j in desired}
    found = set()
    obs = {a: [] for a in arms}
    for r in raw["rows"]:
        k = r["offset" if packed else "batch"]
        check(
            (r["rep"], k) in expected - found and sorted(r["order"]) == sorted(arms),
            "incomplete trial",
        )
        found.add((r["rep"], k))
        tickets = desired[k]
        if packed:
            check(tickets == [tuple(x) for x in r["keys"]], "ticket order")
        else:
            check(
                r["pos"] == [x[1] for x in tickets] and len(r["lengths"]) == 8,
                "selection",
            )
        refs = [src[i]["cold"]["ids"][j] for i, j in tickets]
        for a in arms:
            v = r[a]
            check(
                len(v["ids"]) == len(refs) and 0 < v["ms"] < math.inf and v["peak"] > 0,
                "record",
            )
            if packed:
                widths = [len(x) for x in jobs(tickets, a)]
                check(widths == [x[0] for x in v["groups"]], "batching")
                tokens = sum(g[1] for g in v["groups"])
            else:
                work = plan(r["lengths"], r["pos"], a)
                check(
                    v["prefill"] == sum(work)
                    and not any(v["hits"])
                    and len(v["hits"]) == len(v["steps"]) == sum(bool(x) for x in work),
                    "prefill",
                )
                widths = [len(v["hits"])]
                tokens = v["prefill"]
            failures = [
                (i, j, mismatch(y, ref))
                for (i, j), y, ref in zip(tickets, v["ids"], refs)
                if y != ref
            ]
            obs[a].append(
                (
                    r["rep"],
                    k,
                    r["full"]["ms"],
                    v["ms"],
                    tokens,
                    len(widths),
                    v["peak"],
                    failures,
                )
            )
    check(found == expected, "missing windows")
    out = {}
    for a, values in obs.items():
        # All repeats for a source share one resampling cluster.
        x = compare([(0, k, t0 / repeats, t / repeats) for _, k, t0, t, *_ in values])
        bad = [f for *_, l in values for f in l]
        x.update(
            bad_cases=[list(t) for t in sorted(set(bad))],
            diff=len({(i, j) for i, j, _ in bad}),
            diffs=[
                sum(len(v[-1]) for v in values if v[0] == rep) for rep in range(repeats)
            ],
            calls=sum(v[5] for v in values) // repeats,
            prefill=sum(v[4] for v in values) // repeats,
            peak=round(max(v[6] for v in values) / MIB, 3),
        )
        out[a] = x
    return out


def sweep(model):
    batches = load(model, "-batch")["batches"]
    rows = read(model + "-sweep")["rows"]
    check(
        Counter((r["size"], r["rep"]) for r in rows)
        == Counter((n, i) for n in [1, 2, 4, 8, 16, 75] for i in (0, 1)),
        "sweep",
    )
    out = []
    for size in (1, 2, 4, 8, 16, 75):
        tests = [r for r in rows if r["size"] == size]
        ref = list(windows(batches, size))
        bad = set()
        calls = []
        timings = []
        for r in tests:
            check(len(ref) == len(r["windows"]), "window count")
            for (k, keys), w in zip(ref, r["windows"]):
                check(
                    w["first"] == k and w["end"] == min(k + size, 75) - 1, "flush time"
                )
                observed = []
                for call in w["calls"]:
                    check(len(call["keys"]) == len(call["ids"]), "call")
                    for (i, j), y in zip(call["keys"], call["ids"]):
                        observed.append((i, j))
                        if batches[i]["cold"]["ids"][j] != y:
                            bad.add((i, j))
                check(observed == keys, "coverage")
                calls.append(len(w["calls"]))
        # Arrival sensitivity only: one worker, fixed release interval for source batches.
        for spacing in (0, 50, 250):
            times = []
            for r in tests:
                free = 0.0
                for w in r["windows"]:
                    begin = max(free, w["end"] * spacing)
                    for c in w["calls"]:
                        free = begin + c["elapsed"]
                        times.extend(free - i * spacing for i, j in c["keys"])
            timings.append(round(mean(times), 3))
        out.append(
            {
                "window": size,
                "calls": sum(calls) // 2,
                "diff": len(bad),
                "mean_completion_ms": timings,
                "work_ms": round(
                    math.fsum(
                        w["calls"][-1]["elapsed"] for r in tests for w in r["windows"]
                    )
                    / 2,
                    3,
                ),
            }
        )
    return out


def large():
    d = read("large")
    small = read("slim")
    fit = read("fit")
    rows = d["rows"]
    grid = [
        (2, 512, 32, 4),
        (4, 512, 32, 4),
        (8, 512, 32, 4),
        (2, 2048, 128, 3),
        (4, 2048, 128, 3),
        (8, 2048, 128, 2),
        (4, 4096, 128, 2),
        (2, 8192, 256, 3),
    ]
    check(
        d["model"] == small["model"] == "Qwen2.5-7B-Instruct"
        and d["version"] == small["version"],
        "model",
    )
    check(
        len(rows) == len(small["rows"]) == sum(t[-1] for t in grid), "incomplete grid"
    )
    check(
        small["blocks"] == 144 and small["bytes"] == 144 * 64 * 28 * 4 * 128 * 4,
        "wrong KV",
    )
    minimum = 1 + max(b * ((l + n + 62) // 64) for b, l, n, _ in grid)
    check(
        fit["blocks"] == minimum
        and fit["bytes"] == minimum * 64 * 28 * 4 * 128 * 4
        and fit["model"] == d["model"]
        and fit["version"] == d["version"]
        and len(fit["rows"]) == len(rows),
        "fit KV",
    )
    signatures = [(b, l, n, k) for b, l, n, count in grid for k in range(count)]
    for i, (r, slim) in enumerate(zip(rows, small["rows"])):
        b, l, n, k = signatures[i]
        check(
            (r["b"], r["size"], r["n"], r["rep"]) == (b, l, n, k)
            and sorted(r["order"]) == sorted(LARGE[:-2]),
            "large order",
        )
        check(
            len(r["keys"]) == b * b and sorted(r["chosen"]) == list(range(b)), "lanes"
        )
        check(
            slim["i"] == i
            and slim["mode"] == ("pack" if b * ((l + n + 62) // 64) <= 143 else "half"),
            "pool",
        )
        v = fit["rows"][i]
        check(v["i"] == i and v["mode"] == "pack", "fit width")
        r["fit"] = dict(**v, steps=r["pack"]["steps"])
        r["slim"] = dict(**slim, steps=r[slim["mode"]]["steps"])
        for arm in LARGE:
            v = r[arm]
            check(len(v["ids"]) == b and all(len(y) == n for y in v["ids"]), "decode")
            check(0 < v["ms"] < math.inf and v["peak"] > 0, "measurement")
            check(
                max(x[2] for x in v["steps"])
                < {"slim": 144, "fit": minimum}.get(arm, 304),
                "capacity",
            )
            if arm in ("pack", "reverse"):
                check(
                    len(v["steps"]) == 1 and v["steps"][0] == r["full"]["steps"][0],
                    "shape",
                )
        r["index"] = i
    result = {}
    for b, l, n, count in grid + [(0, 0, 0, len(rows))]:
        cases = [r for r in rows if not b or (r["b"], r["size"], r["n"]) == (b, l, n)]
        label = f"{b}x{l}x{n}" if b else "all"
        z = {
            "count": count,
            "targets": sum(r["b"] for r in cases),
            "unique": len(
                {
                    r["keys"][i * r["b"] + j]
                    for r in cases
                    for i, j in enumerate(r["chosen"])
                }
            ),
        }
        for arm in LARGE:
            pairs = [
                ((r["b"], r["size"]), r["index"], r["full"]["ms"], r[arm]["ms"])
                for r in cases
            ]
            v = compare(pairs)
            failures = [
                (r["index"], i, mismatch(y, c))
                for r in cases
                for i, (y, c) in enumerate(zip(r[arm]["ids"], r["full"]["ids"]))
                if y != c
            ]
            v.update(
                diff=len(failures),
                failures=failures,
                peak=round(max(r[arm]["peak"] for r in cases) / MIB, 3),
                prefill=sum(x[1] for r in cases for x in r[arm]["steps"]),
                blocks=max(x[2] for r in cases for x in r[arm]["steps"]),
            )
            if arm in ("fit", "slim"):
                v["same_shape_diff"] = sum(
                    y != c
                    for r in cases
                    for y, c in zip(r[arm]["ids"], r[r[arm]["mode"]]["ids"])
                )
                v["split_targets"] = sum(
                    r["b"] for r in cases if r[arm]["mode"] == "half"
                )
            z[arm] = v
        result[label] = z
    return result


def gate_curve(windows):
    """Descriptive gate ablation only. Changing the threshold would change replay groups."""
    observations = [
        (gap, s["draft"]["ids"][i] != s["cold"]["ids"][i])
        for w in windows
        for s in w["source"]
        for i, gap in enumerate(s["gaps"])
    ]
    curve = []
    for threshold in (0, 1 / 256, 1 / 128, 1 / 64, 1 / 32, 1 / 16, 1 / 8, 1 / 4):
        selected = sum(g <= threshold for g, _ in observations)
        tp = sum(g <= threshold and diff for g, diff in observations)
        fn = sum(g > threshold and diff for g, diff in observations)
        curve.append(
            {
                "tau": threshold,
                "selected": selected,
                "tp": tp,
                "fp": selected - tp,
                "fn": fn,
                "recall": round(tp / (tp + fn), 5) if tp + fn else None,
                "precision": round(tp / selected, 5) if selected else None,
            }
        )
    return curve


def natural():
    raw = read("natural")
    check(len(raw["windows"]) == 4 and raw["tau"] == 1 / 64, "natural")
    out = {}
    grid = [(2, 512, 32, 8), (4, 2048, 64, 8), (8, 2048, 64, 8), (2, 8192, 128, 4)]
    ref = read("large")
    check(
        raw["model"] == ref["model"] and raw["version"] == ref["version"],
        "natural model",
    )
    for sig, w in zip(grid, raw["windows"]):
        b, l, n = w["b"], w["size"], w["n"]
        check(
            (b, l, n, w["depth"]) == sig and len(w["keys"]) == b * w["depth"],
            "natural grid",
        )
        check(w["prefix"] % 64 == 0, "prefix alignment")
        check(
            sorted(w["order"]) == ["full", "lane", "pack", "subset", "tight"],
            "retry order",
        )
        for s in w["source"]:
            check(sorted(s["order"]) == ["cold", "draft", "warm"], "draft order")
            check(
                len(s["gaps"]) == b and all(0 <= x < math.inf for x in s["gaps"]),
                "gaps",
            )
            check(all(0 < s[a]["ms"] < math.inf for a in s["order"]), "service time")
            check(
                all(0 < s[a + "_prime_ms"] < math.inf for a in ("draft", "warm")),
                "priming",
            )
        src = w["source"]
        check(len(src) == w["depth"] and 0 < w["prefix"] < l, "source")
        tickets = [
            (i, j)
            for i, s in enumerate(src)
            for j, g in enumerate(s["gaps"])
            if g <= raw["tau"]
        ]
        check(tickets == [tuple(t) for t in w["tickets"]], "gate")
        z = {
            "n": len(src) * b,
            "triggers": len(tickets),
            "prefix": w["prefix"],
            "prime_ms": math.fsum(s["draft_prime_ms"] for s in src),
            "warm_prime_ms": math.fsum(s["warm_prime_ms"] for s in src),
        }
        for a in ("cold", "warm", "draft", "subset", "full", "lane", "pack", "tight"):
            plain = a in ("cold", "warm", "draft")
            output = [s[a]["ids"] for s in src] if plain else w[a]["ids"]
            check(
                len(output) == len(src)
                and all(len(y) == b and all(len(t) == n for t in y) for y in output),
                "shape",
            )
            if not plain:
                check(
                    0 <= w[a]["ms"] < math.inf and (not tickets or w[a]["ms"] > 0),
                    "retry time",
                )
                runs = [t for _, t in w[a]["runs"]]
                check(
                    runs == sorted(runs) and all(0 < t <= w[a]["ms"] for t in runs),
                    "retry clock",
                )
                lanes = list(jobs(tickets, a, b)) if tickets else []
                check([len(x) for x in lanes] == [v[0] for v in w[a]["runs"]], "calls")
                check(
                    all(
                        output[i][j] == s["draft"]["ids"][j]
                        for i, s in enumerate(src)
                        for j in range(b)
                        if (i, j) not in tickets
                    ),
                    "untouched",
                )
            failed = {
                (i, j)
                for i, s in enumerate(src)
                for j in range(b)
                if output[i][j] != s["cold"]["ids"][j]
            }
            retry_ms = 0.0 if plain else w[a]["ms"]
            ms = retry_ms + math.fsum(s[a if plain else "draft"]["ms"] for s in src)
            z[a] = {
                "ms": round(ms, 3),
                "retry_ms": round(retry_ms, 3),
                "diff": len(failed),
                "retry_diff": len(failed.intersection(tickets)),
                "missed": len(failed.difference(tickets)),
            }
        out[f"{b}x{l}x{n}"] = z
    out["all"] = {
        k: (math.fsum if k.endswith("_ms") else sum)(x[k] for x in out.values())
        for k in ("n", "triggers", "prime_ms", "warm_prime_ms")
    }
    for a in ("cold", "warm", "draft", "subset", "full", "lane", "pack", "tight"):
        out["all"][a] = {
            k: round(
                (math.fsum if k.endswith("ms") else sum)(
                    x[a][k] for name, x in out.items() if name != "all"
                ),
                3,
            )
            for k in ("ms", "retry_ms", "diff", "retry_diff", "missed")
        }
    return out


def ready(model):
    base = load(model, "-batch")["batches"]
    raw = read(model + "-ready")
    result = {}
    check(len(raw["trials"]) == 9, "online size")
    for r in raw["trials"]:
        gap, arm = r["spacing"], r["policy"]
        todo = [(i, j) for i, x in enumerate(base) for j in x["early"]["retries"]]
        clock = 0.0
        times = []
        bad = []
        for call in r["calls"]:
            start, expected, width = dispatch(todo, clock, gap, arm)
            check(
                call["keys"] == [list(k) for k in expected]
                and call["start"] == start
                and call["width"] == width
                and len(call["ids"]) == len(expected)
                and 0 < call["ms"] < math.inf,
                "noncausal dispatch",
            )
            clock = start + call["ms"]
            todo = todo[len(expected) :]
            for (i, j), y in zip(expected, call["ids"]):
                times.append(clock - i * gap)
                if base[i]["cold"]["ids"][j] != y:
                    bad.append([i, j])
        check(not todo, "not drained")
        result.setdefault(str(gap), {})[arm] = {
            "calls": len(r["calls"]),
            "work_ms": round(math.fsum(c["ms"] for c in r["calls"]), 3),
            "mean_ms": round(mean(times), 3),
            "p95": round(sorted(times)[math.ceil(0.95 * len(times)) - 1], 3),
            "diff": len(bad),
            "bad_cases": bad,
        }
    check(all(len(result[str(i)]) == 3 for i in (0, 50, 250)), "trace coverage")
    return result


def historical(model):
    batches = load(model, "-batch")["batches"]
    return {
        a: {
            label: sum(
                (j in r["early"]["retries"]) == triggered and y != r["cold"]["ids"][j]
                for r in batches
                for j, y in enumerate(r[a]["ids"])
            )
            for label, triggered in (("flagged", True), ("unflagged", False))
        }
        for a in ("warm", "early")
    }


def analyze():
    return {
        "local": {
            m: {
                "historical": historical(m),
                "single": local(m, False),
                "queue": local(m, True),
                "sweep": sweep(m),
                "ready": ready(m),
            }
            for m in MODELS
        },
        "large": large(),
        "natural": natural(),
        "gate_curve": gate_curve(read("natural")["windows"]),
    }


if __name__ == "__main__":
    (DATA / "summary.json").write_text(
        json.dumps(analyze(), indent=2) + "\n", encoding="utf8"
    )
