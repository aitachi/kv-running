"""Offline checks for the engine experiment, including negative results."""
import itertools
import json
import math
import unittest

from examples.engine_analysis import DATA, MODELS, analyze, fit, interval, load, serial


def cal(gap, flip):
    return {"split": "cal", "cold": {"ids": [0]},
            "late": {"ids": [int(flip)], "gaps": [gap]}}


class CalibrationTests(unittest.TestCase):
    def test_strict_rank_bound_with_ties(self):
        # Leave one out: at most one strict record, including tied failures.
        for scores in itertools.product((0., .01, 1.), repeat=5):
            errors = 0
            for i, value in enumerate(scores):
                rows = [cal(s, True) for j, s in enumerate(scores) if j != i]
                errors += value > fit(rows)
            self.assertLessEqual(errors, 1)

    def test_no_misuse(self):
        self.assertEqual(fit([cal(1., False)]), 0.)
        self.assertEqual(fit([cal(.25, True), cal(.2, True)], .01), .25)
        self.assertEqual(fit([cal(0., True)], .01), .01)
        for bad in (-.1, math.inf, math.nan):
            self.assertRaises(ValueError, fit, [cal(bad, False)])
        self.assertRaises(ValueError, fit, [dict(cal(.1, True), split="test")])
        self.assertRaises(ValueError, fit, [])

    def test_bound_condition(self):
        # Check all perturbation corners on a small lattice of signed logits.
        for z in itertools.product((-10., -1., -.9999, 0., 1., 1.0001, 10.), repeat=3):
            a, b, c = sorted(z, reverse=True)
            threshold = (abs(a)+abs(b))/2046 + 2**-24
            if a-b > threshold:
                lo = a - abs(a)/2047 - 2**-25
                hi = max(x + abs(x)/2047 + 2**-25 for x in (b,c))
                self.assertGreater(lo, hi)

    def test_ratio(self):
        self.assertEqual(interval([(1,1,2.,1.),(1,1,4.,2.)], 100), [-50.,-50.])
        self.assertRaises(ValueError, interval, [(0,0,0.,1.)])


class Records(unittest.TestCase):
    def test_tampered_cache_exposure(self):
        broken = load(MODELS[0])
        broken["rows"][-1]["early"]["hits"] = 0
        self.assertRaises(ValueError, serial, broken)

    def test_summary(self):
        archived = json.loads((DATA/"summary.json").read_text(encoding="utf8"))
        for name in MODELS:
            current = analyze(name)
            self.assertEqual(current, archived[name])
            self.assertEqual(current["small"]["all"]["joint"]["n"], 160)
            self.assertEqual(current["serial"]["arms"]["early"]["n"], 324)
