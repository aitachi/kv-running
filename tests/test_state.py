"""Regression and analytic checks with no device dependencies."""

import unittest
from fractions import Fraction

from examples.state_audit import MODELS, analyze, read
from examples.state_bound import FP32_MAX, accept, budget, rank_limit


class Bounds(unittest.TestCase):
    def test_tie(self):
        self.assertFalse(accept(0, 0))
        self.assertFalse(accept(0.125, 0.125))
        self.assertTrue(accept(0.25, 0.125))
        self.assertEqual(budget(576, 1, 0, identical_head=True), 0)
        self.assertGreater(budget(576, 1, 0, reduction=True), 0)
        self.assertEqual(budget(2, 1), 4 * FP32_MAX)

    def test_not_empirical_max_at_99(self):
        self.assertEqual(rank_limit(list(range(30)), 0.05), 29)
        self.assertEqual(rank_limit(list(range(30)), 0.01), float("inf"))

    def test_contract(self):
        for d in [1, 576, 896, 3584, 8192]:
            bound = budget(d, 1, 1, reduction=True)
            self.assertGreater(Fraction(bound), 2 * d + Fraction(4 * d * 65504, 2048))
        for value in [float("nan"), -1, float("inf")]:
            with self.assertRaises(ValueError):
                budget(512, 1, value)

    def test_all_rivals(self):
        hot = [1, 0.5, 0.25]
        cold = [1, 0.5, 1.125]
        shift = [c - h for c, h in zip(cold, hot)]
        self.assertTrue(accept(0.5, shift[1] - shift[0]))
        self.assertFalse(accept(0.5, max(shift) - shift[0]))


class Evidence(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(analyze(), read("summary"))

    def test_old_failures(self):
        old = read("../decision/summary")
        for m in MODELS:
            r = read("summary")[m]["diagnostic"]
            self.assertEqual(
                [(x["id"], x["step"]) for x in r["cases"]],
                [(x["key"], x["step"]) for x in old[m]["trace"]["failures"]],
            )
            self.assertEqual(len(r["both"]["failures"]), 0)
            self.assertEqual(r["both"]["steps"], 3072)

    def test_independent_replay(self):
        d = read("summary")
        self.assertEqual(sum(x["hot"]["n"] for x in d.values()), 13)
        for x in d.values():
            self.assertEqual(x["both"]["n"], 0)
            self.assertEqual(x["verification"]["checked"], 3072)
            self.assertEqual(x["verification"]["hidden_equal"], 3072)
            self.assertEqual(x["verification"]["scores_equal"], 3072)
            self.assertFalse(any(x["verification"]["exact_block_errors"]))
            self.assertEqual(x["verification"]["contract_accept"], 0)
            self.assertEqual(x["actions"], x["false"])
            self.assertEqual(x["within"], 0)
