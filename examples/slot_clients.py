"""Replay fixed four-request groups over real HTTP without tensor instrumentation."""

import json
from pathlib import Path

from risk_live import serve


def replay(data, call, report, dest):
    wanted = [(i, r) for i, r in enumerate(data) if len(r["ps"]) == 4]
    inputs = [p for _, r in wanted for p in r["ps"]]
    offsets = [
        x / 10 for x in json.loads(Path("results/kernel/arrivals.json").read_text())
    ]
    assert len(inputs) == len(offsets) == 84
    baseline = ["hot", "lanes", "pack"]
    bypass = ["cold", "pack", "route"]
    order = baseline + baseline[::-1] + bypass + bypass[::-1]
    for i, k in enumerate(order):
        it = iter(wanted)

        def execute(ps, it=it, k=k, i=i):
            j, r = next(it)
            assert ps == r["ps"]
            h = r["l"] - r["s"]
            tag = f"http-{i}-{j}"
            arm = k
            if arm == "route":
                full = len(ps) * r["l"]
                spec = report["plans"][f"{full}/{len(ps) * r['s']}"]
                arm = (
                    "cold" if all(p["rows"] == full for p in spec.values()) else "pack"
                )
            if arm == "cold":
                out = call(ps, tag, 32, 0, 4 * r["l"], False)
                return {
                    "idx": j,
                    "arm": arm,
                    "prime": None,
                    "gen": out,
                    "final": out["ids"],
                }
            patch = arm if arm != "hot" else False
            prime = call([p[:h] + [100] for p in ps], tag, 1, 0, 4 * r["l"], patch)
            out = call(ps, tag, 32, h, 4 * r["l"], patch)
            return {
                "idx": j,
                "arm": arm,
                "prime": prime,
                "gen": out,
                "final": out["ids"],
            }

        groups, clients = serve(inputs, offsets, 4, execute)
        report["rows"].append({"arm": k, "groups": groups, "clients": clients})
        path = Path(dest + ".tmp")
        path.write_text(json.dumps(report, allow_nan=False))
        path.replace(dest)
        print("http", i, k, max(b for a, b in clients), flush=True)
