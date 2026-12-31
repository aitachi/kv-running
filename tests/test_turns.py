"""Verify separate first-call and follow-up denominators."""

import gzip
import hashlib
import json
import unittest
from pathlib import Path

from examples.turn_audit import CORE, audit, load
from examples.turn_run import policy


class ReuseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit()

    def test_archive(self):
        self.assertEqual(self.result, load("summary"))

    def test_policy(self):
        for k in ("first_hot", "first_pack", "route"):
            self.assertEqual(policy(k, 0, 2048), "cold")
        self.assertEqual(policy("route", 3, 512), "cold")
        self.assertEqual(policy("route", 2, 2048), "pack")
        self.assertEqual(policy("first_hot", 3, 512), "hot")

    def test_positions(self):
        a = self.result["engine"]
        self.assertEqual(a["first_hot"]["n"], 4)
        self.assertEqual(a["first_pack"]["n"], 0)
        for name, n in (("first_path", 1472), ("reuse_path", 4416)):
            for t in ("steps", "equal_hidden", "equal_scores"):
                self.assertEqual(a["first_pack"][name][t], n)
        for k in CORE:
            self.assertEqual(a[k]["cumulative"][-1]["ms"], a[k]["ms"])

    def test_clients(self):
        for k, a in self.result["service"].items():
            if k == "write_effect":
                continue
            self.assertEqual(len(a["runs"]), 4)
            for t in a["runs"]:
                self.assertGreater(t["overlap"], 1)
                self.assertLessEqual(t["p50"], t["p95"])
                self.assertLessEqual(t["p95"], t["ms"])

    def test_write_effect(self):
        d = self.result["service"]
        self.assertEqual(d["write_effect"]["later_added"], ["math-277"])
        self.assertEqual(len(d["write_effect"]["later_fixed"]), 2)
        self.assertEqual(len(d["write_effect"]["later_shared"]), 2)
        self.assertEqual(len(d["write_effect"]["first_only"]), 3)
        for k in CORE:
            self.assertTrue(all(r["monitor_mismatch"] == 0 for r in d[k]["runs"]))
        self.assertEqual(d["first_pack"]["errors"], [])
        self.assertEqual(d["first_pack"]["vs_cold"]["p95"], -30.56)

    def test_local_inputs(self):
        path = Path(__file__).resolve().parents[1] / "build/turn-input.gz"
        if not path.exists():
            self.skipTest("local tokenization bundle not present")
        data = gzip.decompress(path.read_bytes())
        self.assertEqual(hashlib.sha256(data).hexdigest(), load("inputs")["sha256"])
        rows = json.loads(data)
        for i in range(0, 56, 4):
            h = rows[i]["l"] - rows[i]["s"]
            for seq in zip(*(r["ps"] for r in rows[i : i + 4]), strict=True):
                self.assertEqual(len({tuple(p[:h]) for p in seq}), 1)
                self.assertEqual(len({tuple(p[h : h + 64]) for p in seq}), 4)
