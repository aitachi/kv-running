"""Paired numerical diagnostics and interventions. Run only in a single engine."""

import json
import random
from pathlib import Path

from guard_run import cap_prefix, run_one


def mixed(native, placed, attn, count, component, visits=None):
    q, v = attn.q_size, attn.kv_size

    def forward(x):
        y, b = native(x)
        if x.shape[0] != count:
            return y, b
        if visits is not None:
            visits.append(component)
        z, _ = placed(x)
        assert y.shape == z.shape and y.shape[1] == q + 2 * v
        if component == "adaptive":
            # Choose independently per layer and token, using no cold activations.
            dk = (y[:, q : q + v] - z[:, q : q + v]).abs().amax(1, keepdim=True)
            dv = (y[:, q + v :] - z[:, q + v :]).abs().amax(1, keepdim=True)
            import torch

            y[:, q : q + v] = torch.where(dk > dv, z[:, q : q + v], y[:, q : q + v])
            y[:, q + v :] = torch.where(dk <= dv, z[:, q + v :], y[:, q + v :])
        else:
            if "k" in component:
                y[:, q : q + v] = z[:, q : q + v]
            if "v" in component:
                y[:, q + v :] = z[:, q + v :]
        return y, b

    return forward


def diagnostics(study, data, call, compare, save, layers, head, report):
    if study == "guardcomponent":
        from guard_component import evaluate

        return evaluate(data, call, save, layers, report)
    if study == "guarddirection":
        from guard_direction import evaluate

        return evaluate(data, call, save, head, report)
    if study in ("guardqueue", "guardshort"):
        from guard_queue import evaluate

        return evaluate(data, call, save, report)
    if study == "guardpackrows":
        from guard_width import pack

        return pack(data, call, save, report)
    if study == "guardwidth":
        from guard_width import evaluate

        return evaluate(data, call, save, report)
    if study == "guardrows":
        from guard_rows import replay

        return replay(data, call, save)
    if study == "guardoracle":
        from guard_oracle import replay

        return replay(data, call, save, report)
    if study == "guardbound":
        from guard_bound import evaluate

        return evaluate(data, call, save, report)
    if study in ("guardhttp", "guardqa", "guardfit", "guardfull"):
        cfg = None
        if study in ("guardfit", "guardfull"):
            from os import environ

            from guard_bound import calibrate

            src = json.loads(Path(environ["GUARD_CAL"]).read_text())
            assert all(
                src[k] == report[k] for k in ("model", "gpu", "version", "torch")
            )
            cfg = {
                "limit": calibrate(src["rows"][:56], src["head_l1"])["decision"],
                "active": {"320": [True] * 4},
            }
            report["pool"] = 26 if study == "guardfit" else 134
            report["mask"] = cfg
        return serve_test(data, call, save, cfg)
    if study in ("guardlayer", "guardmiss"):
        return layers_test(data, call, save, study == "guardmiss")
    import torch

    # Conservative upper limit on l1 norm, via power-of-two scaling of FP16 to integers.
    with torch.inference_mode():
        report["head_l1"] = (
            max(
                int((w.double().abs() * 2**24).long().sum(1).max())
                for w in head.weight.split(2048)
            )
            / 2**24
        )
    for j, x in enumerate(data):
        if study == "guardbig" and j not in (0, 1, 4, 5, 40, 41, 44, 45):
            continue
        ps = x["ps"]
        h = x["l"] - x["s"] if x["turn"] else 0
        full = x["l"] * len(ps)
        tag = f"warm-{j // 4}"
        if not h:
            # Finish all cold references before priming the shared-prefix namespace.
            refs = {}
            for idx in range(j + 1, j + (2 if study == "guardbig" else 4)):
                base, tensors = call(
                    data[idx]["ps"], f"base-{idx}", 32, 0, full, False, True
                )
                refs[idx] = (base, tuple(t.cpu() for t in tensors))
                del tensors
            save({"idx": j, "prime": call(ps, tag, 32, 0, full)})
            continue
        cold, ref = refs.pop(j)
        out, cur = call(ps, tag, 32, h, full, False, True)
        out["path"] = compare(ref, tuple(t.cpu() for t in cur), out["ids"], cold["ids"])
        del cur, ref
        row = {"idx": j, "cold": cold, "both": out}
        if study == "guardbig":
            with cap_prefix(h):
                row["packed"] = call(ps, tag, 32, h, full, "pack")
                row["early"] = call(
                    ps, tag, 32, h, full, False, False, (True,) * len(ps)
                )
        save(row)


def layers_test(data, call, save, miss=False):
    # Select replay batches by observed risk only. No cold IDs are used by the policy.
    from os import environ

    src = json.loads(Path(environ["GUARD_BASE"]).read_text())
    for row in src["rows"]:
        if miss:
            if row["early"]["retry"] or row["native"]["final"] == row["cold"]["final"]:
                continue
        elif not row["early"]["retry"]:
            continue
        j = row["idx"]
        x = data[j]
        ps = x["ps"]
        h = x["l"] - x["s"]
        full = x["l"] * len(ps)
        tag = f"mix-{j}"
        prime = call(data[j - j % 4]["ps"], tag, 32, 0, full)
        cases = {
            "native": False,
            "pack": "pack",
            "k": ("k", 0, 48),
            "v": ("v", 0, 48),
            "kv": ("kv", 0, 48),
            "front": ("kv", 0, 24),
            "back": ("kv", 36, 48),
            "adaptive": ("adaptive", 0, 48),
        }
        order = list(cases)
        random.Random(731 + j).shuffle(order)
        r = {"idx": j, "prime": prime, "order": order}
        for k in order:
            with cap_prefix(h):
                r[k] = call(ps, tag, 32, h, full, cases[k])
        save(r)


def serve_test(data, call, save, cfg=None):
    from risk_live import serve

    offsets = [
        v / 10
        for v in json.loads(Path("results/kernel/arrivals.json").read_text())[:80]
    ]
    for block in range(2):
        start = block * 20
        ps = [p for r in data[start : start + 20] for p in r["ps"]]
        order = (
            ["cold", "native", "late", "early"]
            if len(data) == 40
            else ["native", "late", "lane", "reuse"]
        )
        if cfg:
            order[2] = "adaptive"
        random.Random(305 + block).shuffle(order)
        for n, k in enumerate(order + order[::-1]):
            seq = iter(range(start, start + 20))
            tag = None

            def dispatch(prompts, seq=seq, k=k, n=n, block=block):
                nonlocal tag
                j = next(seq)
                x = data[j]
                assert x["ps"] == prompts
                if j % 4 == 0 or k == "cold":
                    tag = f"client-{block}-{n}-{j}"
                res, tag = run_one(x, k, tag, call, cfg)
                res["idx"] = j
                return res

            groups, clients = serve(ps, offsets, 4, dispatch)
            save({"idx": block * 8 + n, "arm": k, "clients": clients, "groups": groups})
