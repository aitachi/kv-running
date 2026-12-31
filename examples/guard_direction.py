"""Empirical hot direction thresholds, plus a separate offline envelope control."""

import random
import time


def scores(f, bound):
    gap, tail, norm = f
    return [
        gap,
        gap / max(norm, 1e-12),
        min(gap / max(norm, 1e-12), tail / (2 * bound)),
    ]


def fit_lanes(src):
    limits = {}
    for r in src["rows"][:56]:
        if "hot" not in r:
            continue
        hit = str(r["hot"]["hit"])
        for i, c in enumerate(r["cases"]):
            key = f"{hit}-{i}"
            limits.setdefault(key, 0.0)
            if r["hot"]["ids"][i] != r["cold"]["ids"][i]:
                feature = r["hot"]["features"][i][c["end"] - 1]
                limits[key] = max(limits[key], scores(feature, src["bound"])[2])
    return limits


def local_alarm(hot, limits, bound):
    return any(
        scores(f, bound)[2] <= limits[f"{hot['hit']}-{i}"]
        for i, row in enumerate(hot["features"])
        for f in row
    )


def evaluate(data, call, save, head, report):
    import json
    import os
    from pathlib import Path

    import torch

    assert len(data) in (112, 56)
    if os.getenv("DIR_STOP") == "1":
        from guard_stop import evaluate as run_stop

        return run_stop(data, call, save, report)
    if os.getenv("DIR_FROZEN"):
        base = json.loads(Path(os.environ["DIR_FROZEN"]).read_bytes())
        assert all(base[k] == report[k] for k in ("model", "torch", "gpu", "version"))
        for key in ("thresholds", "envelope", "bound"):
            report[key] = base[key]
        report["limits"] = fit_lanes(base)
        trial = len(data) == 56
        for start in range(0 if trial else 56, len(data), 4):
            total = data[start]["l"] * len(data[start]["ps"])
            arms = ["native", "direction", "local"]
            if trial:
                arms.extend(["cold", "pooled", "gap"])
            random.Random(8000 + start).shuffle(arms)
            for k in arms:
                tag = f"tail-{k}-{start}"
                save(
                    {
                        "idx": start,
                        "arm": k,
                        "prime": call(data[start]["ps"], tag, 32, 0, total),
                    }
                )
                for j in range(start + 1, start + 4):
                    x = data[j]
                    if k == "cold":
                        tag = f"cold-{j}"
                    hot = call(
                        x["ps"],
                        tag,
                        32,
                        0 if k == "cold" else x["l"] - x["s"],
                        total,
                        False,
                        False,
                        False
                        if k in ("cold", "native")
                        else "rows"
                        if k == "gap"
                        else "dir",
                    )
                    stamp = time.perf_counter()
                    fire = False
                    if k == "direction":
                        fire = any(
                            scores(f, report["bound"])[2] <= report["thresholds"][2]
                            for row in hot["features"]
                            for f in row
                        )
                    if k == "local":
                        fire = local_alarm(hot, report["limits"], report["bound"])
                    if k == "pooled":
                        limits = {
                            i: (a + 2 * report["thresholds"][2]) / 3
                            for i, a in report["limits"].items()
                        }
                        fire = local_alarm(hot, limits, report["bound"])
                    if k == "gap":
                        fire = hot["gap"] <= report["thresholds"][0]
                    check = (time.perf_counter() - stamp) * 1000
                    retry = None
                    if fire:
                        tag = f"tail-redo-{k}-{j}"
                        retry = call(x["ps"], tag, 32, 0, total)
                    save(
                        {
                            "idx": j,
                            "arm": k,
                            "hot": hot,
                            "retry": retry,
                            "check_ms": check,
                        }
                    )
        return
    t = time.perf_counter()
    bound = (
        max(float(w.double().norm(dim=1).max()) for w in head.weight.split(2048)) + 1e-6
    )
    report.update(bound=bound, norm_ms=(time.perf_counter() - t) * 1000)
    thresholds = [0.0, 0.0, 0.0]
    env = [0.0, 0.0, 0.0]
    reduced = report.get("token_budget") == 4096
    projection = [0.0] * 3
    for start in range(0, 112, 4):
        x = data[start]
        h = x["l"] - x["s"]
        total = x["l"] * len(x["ps"])
        tag = f"dir-{start}"
        refs = []
        for j in range(start + 1, start + 4):
            cold, (hc, zc) = call(data[j]["ps"], f"ref-{j}", 32, 0, total, False, True)
            refs.append((cold, hc.cpu(), zc.cpu()))
            del hc, zc
        prime = call(x["ps"], tag, 32, 0, total)
        save({"idx": start, "prime": prime})
        for j in range(start + 1, start + 4):
            cold, hc, zc = refs.pop(0)
            hot, (hw, zw) = call(data[j]["ps"], tag, 32, h, total, False, True, "dir")
            if report.get("token_budget") == 4096:
                # Only label building is moved to CPU. Timed inference still runs on the GPU.
                ix = zw.topk(3, dim=-1).indices[:, :, :2]
                w = head.weight[ix].cpu().double()
                ab = ix.cpu()
                dh = hc.double() - hw.cpu().double()
                dz = zc.double() - zw.cpu().double()
            else:
                dh = hc.cuda().double() - hw.double()
                dz = zc.cuda().double() - zw.double()
                ab = zw.topk(2, dim=-1).indices
                w = head.weight[ab].double()
            pair = (w[:, :, 0] - w[:, :, 1]) * dh
            loss = dz.gather(-1, ab)
            residual = (loss[:, :, 0] - loss[:, :, 1] - pair.sum(-1)).abs()
            obs = (
                torch.stack((dh.norm(dim=-1), residual, 2 * dz.abs().amax(-1)), dim=-1)
                .transpose(0, 1)
                .tolist()
            )
            if reduced:
                # A signed pair loss and a tail-only logit shift, never accessed by timed inference.
                signed = -pair.sum(-1)
                dz.scatter_(-1, ab, -torch.inf)
                tail_loss = dz.amax(-1) - loss[:, :, 0]
                details = (
                    torch.stack((signed, tail_loss), dim=-1).transpose(0, 1).tolist()
                )
            del dh, dz, hw, zw, w, loss, pair, ab
            cases = []
            for a, b, f, err in zip(
                cold["ids"], hot["ids"], hot["features"], obs, strict=True
            ):
                end = next(
                    (
                        k + 1
                        for k, (u, v) in enumerate(zip(a, b, strict=True))
                        if u != v
                    ),
                    32,
                )
                maxima = [max(v) for v in zip(*err[:end], strict=True)]
                if j < 56:
                    env = list(map(max, env, maxima))
                    if a != b:
                        thresholds = list(
                            map(max, thresholds, scores(f[end - 1], bound))
                        )
                cases.append({"end": end, "maxima": maxima, "last": err[end - 1]})
                if reduced:
                    extra = details[len(cases) - 1][:end]
                    cases[-1]["steps"] = [
                        v + w for v, w in zip(err[:end], extra, strict=True)
                    ]
                    if j < 56:
                        for (_, _, d), (_, e, _, signed_loss, tail_loss) in zip(
                            f[:end], cases[-1]["steps"], strict=True
                        ):
                            if not d:
                                assert signed_loss == 0
                            projection = list(
                                map(
                                    max,
                                    projection,
                                    [signed_loss / d if d else 0, e, tail_loss],
                                )
                            )
            save({"idx": j, "cold": cold, "hot": hot, "cases": cases})
        if start == 52:
            report.update(thresholds=thresholds, envelope=env)
            if reduced:
                report["projection"] = projection
        if start >= 56:
            arms = ["native", "gap", "direction", "envelope"]
            if reduced:
                arms.append("projection")
            random.Random(start + 149).shuffle(arms)
            for k in arms:
                tag = f"test-{k}-{start}"
                a = call(x["ps"], tag, 32, 0, total)
                batch = []
                for j in range(start + 1, start + 4):
                    d = call(
                        data[j]["ps"],
                        tag,
                        32,
                        h,
                        total,
                        False,
                        False,
                        False if k == "native" else "rows" if k == "gap" else "dir",
                    )
                    t = time.perf_counter()
                    fire = False
                    if k == "gap":
                        fire = d["gap"] <= thresholds[0]
                    if k == "direction":
                        fire = any(
                            scores(f, bound)[2] <= thresholds[2]
                            for row in d["features"]
                            for f in row
                        )
                    if k in ("envelope", "projection"):
                        limit = env if k == "envelope" else projection
                        fire = any(
                            g <= n * limit[0] + limit[1] or tail <= limit[2]
                            for row in d["features"]
                            for g, tail, n in row
                        )
                    overhead = (time.perf_counter() - t) * 1000
                    retry = (
                        call(data[j]["ps"], f"redo-{k}-{j}", 32, 0, total)
                        if fire
                        else None
                    )
                    if fire:
                        tag = f"redo-{k}-{j}"
                    batch.append({"draft": d, "retry": retry, "check_ms": overhead})
                save({"idx": start, "arm": k, "prime": a, "batch": batch})
