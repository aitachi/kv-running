"""Integrity checks on archived trajectories and online decision boundaries."""
import json
import unittest
from unittest.mock import Mock

from examples.stability_analysis import DATA, analyze, validate
from examples.stability_policy import BYTES_PER_TOKEN, Policy, fit, guarded, margin


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy(1/64, 256*BYTES_PER_TOKEN, {"known": 1, "negative": -1})
        self.cold = Mock(return_value={"hits": 0, "ids": [4]})
        self.warm = Mock(return_value={"hits": 256, "ids": [1, 2], "gaps": [1, .2]})

    def test_no_oracle(self):
        self.assertEqual(guarded(self.policy, "known", 256, self.warm, self.cold)[0], "accept")
        self.cold.assert_not_called()

    def test_early_bypass(self):
        for group, n in [("new", 256), ("negative", 256), ("known", 320), ("known", 63)]:
            self.assertEqual(guarded(self.policy, group, n, self.warm, self.cold)[0], "bypass")
        self.warm.assert_not_called()

    def test_late_tie_and_invalid_data(self):
        for gaps in ([1., 1/64], [1., 0], [1., float("nan")], [], [1.]):
            self.warm.return_value["gaps"] = gaps
            action, final = guarded(self.policy, "known", 256, self.warm, self.cold)
            self.assertEqual((action, final["ids"]), ("retry", [4]))

    def test_missed_pages(self):
        self.warm.return_value["hits"] = 64
        self.assertEqual(guarded(self.policy, "known", 256, self.warm, self.cold)[0], "retry")
        self.cold.return_value["hits"] = 64
        self.assertRaises(ValueError, guarded, self.policy, "known", 256, self.warm, self.cold)

    def test_top_two(self):
        self.assertEqual(margin({"c": -2, "a": -1, "b": -1.25}), .25)
        self.assertRaises(ValueError, margin, {"a": 0})
        self.assertRaises(ValueError, margin, {"a": 0, "b": float("nan")})
        self.assertRaises(ValueError, Policy, -1, 1, {})
        self.assertRaises(ValueError, Policy, 0, -1, {})

    def test_no_holdout_training(self):
        self.assertRaises(ValueError, fit, [{"split": "test"}])


class StudyTests(unittest.TestCase):
    def test_trajectory(self):
        raw = json.loads((DATA / "adaptive.json").read_text())
        _, test = validate(raw)
        self.assertEqual(len(test), 324)
        raw["rows"][-1]["gate_ms"] = 0
        self.assertRaises(ValueError, validate, raw)

    def test_matched_results(self):
        load = lambda f: json.loads((DATA / f).read_text())
        result = analyze(load("adaptive.json"), load("adaptive_inv.json"))
        stored = load("summary.json")
        self.assertEqual(result["diagnostics"], stored["diagnostics"])
        self.assertEqual(result["cases"], stored["cases"])
        self.assertEqual(result["gate_vs_warm"], stored["gate_vs_warm"])
        for group, arms in result["holdout"].items():
            for key, record in arms.items():
                compare = stored["holdout"][group][key]
                self.assertEqual(record["changed"], compare["changed"])
                self.assertAlmostEqual(record["mean_ms"], compare["mean_ms"], delta=.001)
                for x, y in zip(record["percentile95"], compare["percentile95"]):
                    self.assertAlmostEqual(x, y, delta=.001)
