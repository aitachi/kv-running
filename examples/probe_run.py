"""Paired writes/reads, frozen KV swaps and a prospective retry comparison."""

import json
import random
from pathlib import Path

CASES = [9, 17, 21, 27, 29, 46]
POLICIES = ["cold", "native", "pack", "tie", "margin"]


def execute(study, data, call, compare, report, dest, layers):
    def save(row):
        report["rows"].append(row)
        p = Path(dest + ".tmp")
        p.write_text(json.dumps(report, allow_nan=False))
        p.replace(dest)
        print("done", row["idx"], flush=True)

    if study == "cross":
        cross(data, call, compare, save)
    elif study in ("repair", "repair2"):
        repair(data, call, layers, save, 29 if study == "repair" else 17)
    elif study == "timeline":
        for j, x in enumerate(data):
            h = x["l"] - x["s"] if x["turn"] else 0
            gen, (_, z) = call(
                x["ps"], f"trace-{j // 4}", 32, h, len(x["ps"]) * x["l"], False, True
            )
            gaps = (
                z.float()
                .topk(2, dim=-1)
                .values.diff(dim=-1)
                .abs()
                .squeeze(-1)
                .T.tolist()
            )
            save({"idx": j, "gen": gen, "gaps": gaps})
    elif study == "live":
        live(data, call, save)
    else:
        screen(data, call, save)


def cross(data, call, compare, save):
    rng = random.Random(8821)
    for j in CASES:
        x = data[j]
        ps = x["ps"]
        first = data[j - j % 4]["ps"]
        h = x["l"] - x["s"]
        full = x["l"] * len(ps)
        rec = {"idx": j, "keys": x["keys"], "l": x["l"]}
        rec["cold"], ref = call(ps, f"ref{j}", 32, 0, full, False, True)
        ref = tuple(t.cpu() for t in ref)
        order = [
            a + "_" + b
            for a in ("short", "aligned", "real")
            for b in ("native", "pack")
        ]
        rng.shuffle(order)
        rec["order"] = order
        for k in order:
            a, b = k.split("_")
            tag = f"g{j}-{k}"
            source = first if a == "real" else [p[:h] + [100] for p in ps]
            prime = call(
                source,
                tag,
                32 if a == "real" else 1,
                0,
                full,
                "pack" if a == "aligned" else False,
            )
            out, tensors = call(
                ps, tag, 32, h, full, "pack" if b == "pack" else False, True
            )
            out["path"] = compare(
                ref, tuple(t.cpu() for t in tensors), out["ids"], rec["cold"]["ids"]
            )
            del tensors
            out["prime"] = prime
            rec[k] = out
        save(rec)


def repair(data, call, layers, save, j):
    key, winner, alt = {29: ("math-277", 10061, 6771), 17: ("math-3611", 5512, 5338)}[j]
    x = data[j]
    lane = x["keys"].index(key)
    h = x["l"] - x["s"]
    full = 4 * x["l"]
    bank = {}
    states = {}

    def trial(source, action, lo, hi):
        label = f"{source}-{action}-{lo}-{hi}"
        tag = "swap-" + label
        ps = data[j - 1]["ps"] if source == "real" else [p[:h] + [100] for p in x["ps"]]
        width = len(ps[0])
        handles = []
        touched = set()

        def make_hook(i, attn):
            def hook(mod, args, out):
                z = out[0] if isinstance(out, tuple) else out
                if z.shape[0] <= 4:
                    return
                assert z.shape[0] == width * 4 and i not in touched
                touched.add(i)
                q = attn.q_size
                v = attn.kv_size
                assert z.shape[1] == q + 2 * v
                kv = z[lane * width : lane * width + h, q:].reshape(h, 2, v)
                if action == "capture":
                    bank[source, i] = kv.detach().clone()
                    return
                other = "short" if source == "real" else "real"
                for t, key in enumerate("kv"):
                    donor = other if lo <= i < hi and key in action else source
                    kv[:, t].copy_(bank[donor, i][:, t])

            return hook

        try:
            for i, layer in enumerate(layers):
                m = layer.self_attn
                handles.append(m.qkv_proj.register_forward_hook(make_hook(i, m)))
            prime = call(ps, tag, 1, 0, full)
            assert len(touched) == len(layers)
        finally:
            for handle in handles:
                handle.remove()
        out, (hs, zs) = call(x["ps"], tag, 1, h, full, False, True)
        state = hs[0, lane].float()
        z = zs[0, lane].float()
        if action == "capture":
            states[source] = (state.clone(), z.clone())
        return {
            "idx": label,
            "source": source,
            "action": action,
            "range": [lo, hi],
            "lane": lane,
            "prime": prime,
            "gen": out,
            "pair": [float(z[winner]), float(z[alt])],
            "gap": float(z.topk(2).values.diff().abs().item()),
            "distance": {
                k: [float((state - a).abs().max()), float((z - b).abs().max())]
                for k, (a, b) in states.items()
            },
        }

    for src in ("real", "short"):
        save(trial(src, "capture", 0, 48))
    assert len(bank) == 96
    for src in ("real", "short"):
        for action in ("self", "k", "v", "kv"):
            row = trial(src, action, 0, 48)
            if action == "self":
                row["input_diff"] = [
                    [
                        float(
                            (bank["real", i][:, t] - bank["short", i][:, t]).abs().max()
                        )
                        for t in (0, 1)
                    ]
                    for i in range(48)
                ]
            save(row)
        for lo, hi in [(0, 24), (24, 48), (0, 12), (12, 24), (24, 36), (36, 48)]:
            save(trial(src, "kv", lo, hi))


def screen(data, call, save):
    rng = random.Random(8277)
    for g in range(14):
        order = POLICIES.copy()
        rng.shuffle(order)
        batch = [{"idx": j, "order": order} for j in range(g * 4, g * 4 + 4)]
        for k in order:
            tag = f"group-{g}-{k}"
            for r in batch:
                j = r["idx"]
                x = data[j]
                tag, r[k] = attempt(call, x, k, j, tag, 0)
        for r in batch:
            save(r)


def attempt(call, x, k, j, tag, run):
    ps = x["ps"]
    h = x["l"] - x["s"] if x["turn"] and k != "cold" else 0
    full = len(ps) * x["l"]
    if not h:
        tag = f"{run}-init-{j}-{k}"
    gate = bool(h and k in ("tie", "margin"))
    out = call(
        ps,
        tag,
        32,
        h,
        full,
        "pack" if h and k == "pack" else False,
        False,
        gate,
    )
    retry = None
    if gate and out["gap"] <= (0 if k == "tie" else 1 / 32):
        tag = f"{run}-retry-{j}-{k}"
        retry = call(ps, tag, 32, 0, full)
    return tag, {"draft": out, "retry": retry, "ids": (retry or out)["ids"]}


def live(data, call, save):
    from risk_live import serve

    offsets = [
        v / 10
        for v in json.loads(Path("results/kernel/arrivals.json").read_text())[:80]
    ]
    for block in range(2):
        start = 20 * block
        inputs = [p for x in data[start : start + 20] for p in x["ps"]]
        assert len(inputs) == len(offsets) == 80
        order = POLICIES.copy()
        random.Random(427 + block).shuffle(order)
        for i, k in enumerate(order + order[::-1]):
            it = iter(range(start, start + 20))
            tag = None

            def dispatch(ps, it=it, k=k, i=i):
                nonlocal tag
                j = next(it)
                assert ps == data[j]["ps"]
                tag, res = attempt(call, data[j], k, j, tag, i)
                res["final"] = res.pop("ids")
                return dict(idx=j, **res)

            groups, clients = serve(inputs, offsets, 4, dispatch)
            save(
                {
                    "idx": block * 10 + i,
                    "block": block,
                    "arm": k,
                    "groups": groups,
                    "clients": clients,
                }
            )
