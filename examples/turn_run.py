"""One prefix, four suffixes. Compare explicit writes with a real cold first call."""

import json
import random
from pathlib import Path

ARMS = ("cold", "hot", "pack", "first_hot", "first_pack", "route")


def policy(k, turn, length):
    if k == "cold" or (k == "route" and length == 512):
        return "cold"
    if k in ("first_hot", "first_pack", "route") and not turn:
        return "cold"
    return "hot" if k in ("hot", "first_hot") else "pack"


def execute(study, data, call, compare, report, dest):
    def save():
        tmp = Path(dest + ".tmp")
        tmp.write_text(json.dumps(report, allow_nan=False))
        tmp.replace(dest)

    def step(j, k, run, record):
        r = data[j]
        ps = r["ps"]
        h = r["l"] - r["s"]
        full = len(ps) * r["l"]
        arm = policy(k, r["turn"], r["l"])
        tag = f"multi-{run}-{k}-{r['group']}"
        if k == "cold" or (k == "route" and r["l"] == 512):
            tag += f"-{r['turn']}"
        patch = "pack" if arm == "pack" else False
        prime = None
        if k in ("hot", "pack") and r["turn"] == 0:
            prime = call([p[:h] + [100] for p in ps], tag, 1, 0, full, patch)
        ret = call(ps, tag, 32, h if arm != "cold" else 0, full, patch, record)
        if record:
            gen, states = ret
            states = tuple(x.cpu() for x in states)
        else:
            gen, states = ret, None
        return {
            "idx": j,
            "arm": arm,
            "gen": gen,
            "prime": prime,
            "final": gen["ids"],
        }, states

    if study == "turns":
        rng = random.Random(771)
        for g in range(14):
            order = ["cold", "first_hot", "first_pack"]
            rng.shuffle(order)
            rows = [{"idx": j, "order": order} for j in range(4 * g, 4 * g + 4)]
            cache = {}
            for k in order:
                for row in rows:
                    j = row["idx"]
                    res, cache[j, k] = step(j, k, 0, True)
                    row[k] = res["gen"]
            for row in rows:
                j = row["idx"]
                for k in ("first_hot", "first_pack"):
                    row[k]["path"] = compare(
                        cache[j, "cold"], cache[j, k], row[k]["ids"], row["cold"]["ids"]
                    )
            report["rows"].extend(rows)
            cache.clear()
            save()
            print("group", g, flush=True)
        return

    from risk_live import serve

    offsets = [
        x / 10
        for x in json.loads(Path("results/kernel/arrivals.json").read_text())[:80]
    ]
    for block in range(2):
        start = 20 * block
        inputs = [p for x in data[start : start + 20] for p in x["ps"]]
        assert len(inputs) == len(offsets) == 80
        base = list(ARMS)
        random.Random(146 + block).shuffle(base)
        for i, k in enumerate(base + base[::-1]):
            it = iter(range(start, start + 20))

            def dispatch(ps, k=k, it=it, i=i, block=block):
                j = next(it)
                assert ps == data[j]["ps"]
                return step(j, k, block * 12 + i, False)[0]

            groups, clients = serve(inputs, offsets, 4, dispatch)
            report["rows"].append(
                {"block": block, "arm": k, "groups": groups, "clients": clients}
            )
            save()
            print("http", block, i, k, max(b for a, b in clients), flush=True)
