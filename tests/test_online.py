"""Exchangeability, split integrity and no counterfactual extra retries."""

import itertools
import unittest

from examples.online_audit import D, analyze, first, read, score, validate


class GateTests(unittest.TestCase):
    def test_rank_with_ties(self):
        for scores in itertools.product([-1, 0, 1, 2], repeat=5):
            for k in range(1, 5):
                bad = sum(
                    v > sorted(scores[:i] + scores[i + 1 :], reverse=True)[k - 1]
                    for i, v in enumerate(scores)
                )
                self.assertLessEqual(bad, k)

    def test_prefix(self):
        a = [0] * 32
        z = [0] * 31 + [1]
        self.assertEqual(first(a, z), 31)
        r = {"watch": {"ids": [z], "gaps": [[0] * 31 + [0.125]]}, "cold": {"ids": [a]}}
        self.assertEqual(score(r), (0.125, 1))
        with self.assertRaises(ValueError):
            first(a, z[:-1])

    def test_runs(self):
        result = analyze()
        self.assertEqual(result, read(D / "summary.json"))
        ids = []
        for m in ("q05", "smol", "7b"):
            rows = read(D / (m + "-std.json"))["batches"]
            ids.append([r["keys"] for r in rows])
            cal = {k for r in rows[:49] for k in r["keys"]}
            test = {k for r in rows[49:] for k in r["keys"]}
            self.assertEqual((len(cal), len(test), len(cal & test)), (182, 274, 0))
            risk = result[m]
            last = risk["retries"]
            for f in risk["frontier"]:
                self.assertLessEqual(f["calls"], last)
                last = f["calls"]
            for r in rows[49:]:
                validate(r, risk["budget"])
        self.assertEqual(ids[0], ids[1])
        self.assertEqual(ids[1], ids[2])
