"""Regression checks for the same-shape control and compressed row assignment."""

import json
import unittest
from collections import Counter
from itertools import product

from examples.row_audit import ROOT, audit, reduction
from examples.row_pack import assign, heights, layout


class Placement(unittest.TestCase):
    def test_capacity_equivalence(self):
        for size in range(1, 5):
            for pattern in product(range(2), repeat=size):
                for target in product(range(2), repeat=3):
                    ids = assign(target, pattern)
                    self.assertEqual(
                        ids is not None, not (Counter(target) - Counter(pattern))
                    )
                    if ids is not None:
                        self.assertEqual(len(set(ids)), 3)
                        self.assertEqual(tuple(pattern[i] for i in ids), target)

    def test_layout(self):
        self.assertEqual(layout(2, 5, 3, 2), [3, 4, 8, 9])
        with self.assertRaises(ValueError):
            layout(3, 3, 1, 3)
        for n, full in [(256, 8192), (1028, 2048), (6916, 8192)]:
            grid = heights(n, full)
            self.assertEqual((grid[0], grid[-1]), (n, full))

    def test_archive(self):
        data = json.loads((ROOT / "summary.json").read_text())
        for name in ("pilot", "coarse", "case", "all"):
            self.assertEqual(audit(name), data[name])
        self.assertEqual(reduction(), data["reduce"])

    def test_pilot(self):
        a = audit("pilot")
        self.assertEqual(
            [a[k]["n"] for k in ("hot", "compact", "shift", "lanes")], [4, 4, 2, 0]
        )

    def test_32b_case(self):
        a = audit("case")
        self.assertEqual(a["repeat_changes"], {"hot": 0, "cold": 0})
        self.assertEqual({f["arm"] for f in a["failures"]}, {"hot", "compact", "shift"})
        self.assertEqual(
            {(f["key"], f["step"], f["cold_id"], f["other_id"]) for f in a["failures"]},
            {("math-4677", 18, 1191, 1156)},
        )
        self.assertEqual(a["pack"]["path"]["equal_scores"], 128)

    def test_weights(self):
        from examples.lt_audit import read

        for k, files in json.loads((ROOT / "hashes.json").read_text()).items():
            prev = {r["Name"]: r["Sha256"] for r in read("weights")["Qwen/" + k]}
            self.assertEqual(
                files,
                {
                    t: h
                    for t, h in prev.items()
                    if t.endswith((".safetensors", ".json"))
                },
            )

    def test_matched_transfer(self):
        a = audit("all")
        self.assertEqual(a["repeat_changes"], {"hot": 0, "cold": 0})
        self.assertEqual(a["hot"]["n"], 4)
        for arm in ["lanes", "pack"]:
            self.assertEqual(a[arm]["n"], 0)
            self.assertEqual(a[arm]["path"]["equal_hidden"], 3072)
            self.assertEqual(a[arm]["path"]["equal_scores"], 3072)
        self.assertEqual(a["pack"]["vs_lanes"][0], -44.86)
        self.assertEqual(a["pack"]["delta"][0], 66.51)
