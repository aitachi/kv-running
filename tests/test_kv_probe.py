"""Auditable numerical conditions, not a production certificate."""

import itertools
import json
import unittest

from examples.kv_diagnosis import OUT, alarm, analyze


def winner(z):
    return max(range(len(z)), key=z.__getitem__)


class ProbeTests(unittest.TestCase):
    def test_exact_tie_boundary(self):
        # For each integer vocabulary and radius, decide existence of a perturbation.
        # Shift each perturbation so that its smallest component is zero.
        for z in itertools.product(range(4), repeat=3):
            i = winner(z)
            j = max((k for k in range(3) if k != i), key=z.__getitem__)
            for tau in (1, 2):
                expected = any(
                    winner([v + x for v, x in zip(z, d)]) != i
                    for d in itertools.product(range(tau + 1), repeat=3)
                )
                self.assertEqual(
                    alarm([i], [j], [z[i] - z[j]], tau, "direction"), expected
                )

    def test_tie_direction(self):
        self.assertTrue(alarm([2], [1], [1 / 64], 1 / 64, "direction"))
        self.assertFalse(alarm([1], [2], [1 / 64], 1 / 64, "direction"))
        self.assertTrue(alarm([1], [2], [0], 1 / 64, "direction"))
        self.assertRaises(ValueError, alarm, [1], [1], [0], 1 / 64, "direction")

    def test_raw(self):
        data = analyze()
        self.assertEqual(
            data, json.loads((OUT / "summary.json").read_text(encoding="utf8"))
        )
        for x in data["cases"]:
            self.assertEqual(x["hot"], x["sham"])
            self.assertEqual(x["hot"]["flip"], 26)
            self.assertEqual(x["all"]["flip"], 0)
        for m in data["boundary"].values():
            for g in m.values():
                for s in ("256", "320", "384"):
                    r = g[s]
                    self.assertLessEqual(r["direction"]["fp"], r["fixed"]["fp"])
                    self.assertGreaterEqual(r["direction"]["fn"], r["fixed"]["fn"])
                    for k in ("tie", "direction", "fixed"):
                        self.assertEqual(r[k]["tp"] + r[k]["fn"], r["diff"])
