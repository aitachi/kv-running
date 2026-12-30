"""CPU tests for response-capacity and one-use validation."""

import itertools
import unittest

from examples.slot_audit import audit, load
from examples.slot_capacity import solve


class TestCapacity(unittest.TestCase):
    def test_repeated_call(self):
        self.assertEqual(
            solve({"demand": [4], "supply": [[2, 2], [5, 4]]})["minimum"], 4
        )

    def test_brute_force(self):
        options = [[1, 0, 1], [2, 1, 1], [3, 3, 0], [4, 1, 3], [6, 3, 3]]
        for a, b in itertools.product(range(1, 4), repeat=2):
            cost = 6
            for sizes in itertools.product(range(7), range(4), range(3), range(2)):
                if all(
                    sum(s * r[j] for s, r in zip(sizes, options[:4], strict=True)) >= t
                    for j, t in enumerate((a, b), 1)
                ):
                    cost = min(
                        cost,
                        sum(s * r[0] for s, r in zip(sizes, options[:4], strict=True)),
                    )
            self.assertEqual(
                solve({"demand": [a, b], "supply": options})["minimum"], cost
            )

    def test_archive(self):
        self.assertEqual(audit(), load("summary"))

    def test_holdout(self):
        x = load("summary")["fresh"]
        self.assertEqual(x["hot"]["n"], 5)
        for k in ("pack", "lanes"):
            self.assertEqual(x[k]["n"], 0)
            self.assertEqual(x[k]["path"]["equal_scores"], 3328)
            self.assertEqual(x[k]["path"]["equal_hidden"], 3328)
        for c in x["capacity"].values():
            self.assertEqual(c["minimum"], 2048)
            self.assertEqual(c["bound"], "2048")
            self.assertEqual(c["rate"], "1/16")

    def test_http(self):
        a = load("summary")
        for phase in ("route", "clients"):
            for k, t in a[phase].items():
                self.assertEqual(len(t["runs"]), 2)
                self.assertEqual(
                    [r["errors"] for r in t["runs"]], [4, 4] if k == "hot" else [0, 0]
                )
        self.assertLess(a["route"]["cold"]["p95"], a["route"]["route"]["p95"])
        self.assertLess(a["route"]["route"]["p95"], a["route"]["pack"]["p95"])

    def test_integrity(self):
        import hashlib
        import json

        from examples.slot_audit import D

        self.assertEqual(
            load("weights"),
            json.loads((D.parent / "placement/hashes.json").read_text())[
                "Qwen2.5-14B-Instruct-AWQ"
            ],
        )
        for name, h in load("environment")["sha256"].items():
            self.assertEqual(
                hashlib.sha256((D / (name + ".json")).read_bytes()).hexdigest(), h
            )

    def test_grid(self):
        for r in load("sweep")["rows"].values():
            x = solve(r)
            self.assertEqual(sum(x["calls"]), x["minimum"])
            for j, t in enumerate(r["demand"]):
                self.assertGreaterEqual(
                    sum(r["supply"][m - 1][j + 1] for m in x["calls"]), t
                )
