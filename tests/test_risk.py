"""Check independent rows, recovered output identities and threshold constraints."""

import json
import unittest

from examples.risk_analysis import analyze, offline, peak_clients, read, validate
from examples.risk_gate import CAP, decide, optimize, train


class RiskTests(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(
            decide([[0.0, 0.0, 1.0, 1.0], [1.0, 1.0, CAP, 1.0]], [-1, CAP]), [1]
        )
        self.assertEqual(decide([[0.0, 1.0, -1.0, -1.0]], [0.0, -1.0]), [0])
        self.assertRaises(ValueError, decide, [[0.0] * 3], [0, 0])
        self.assertRaises(ValueError, optimize, [])
        self.assertRaises(ValueError, optimize, [{}], 3)

    def test_toy_fit(self):
        sample = [
            {
                "cold": [[1, 1, 1, 1], [1, 1, 2, 2]],
                "draft": [[1, 1, 1, 1], [1, 1, 0, 0]],
                "gaps": [[0.0, 1.0, 1.0, 1.0], [0.0, 1.0, CAP, 1.0]],
            }
        ]
        self.assertEqual(train(sample), [-1.0, CAP])
        self.assertEqual(optimize(sample), [-1.0, -1.0, CAP, -1.0])
        self.assertEqual(
            offline(sample, optimize(sample)), {"tp": 1, "fp": 0, "fn": 0, "calls": 1}
        )

    def test_no_positives(self):
        good = [{"cold": [[1] * 4], "draft": [[1] * 4], "gaps": [[0.0] * 4]}]
        self.assertEqual(train(good), [0.0, 0.0])
        self.assertEqual(optimize(good), [-1.0] * 4)

    def test_clients(self):
        self.assertEqual(peak_clients([(0, 2), (1, 4), (2, 3)]), 2)

    def test_reject_corruption(self):
        d = read("7b-normal")
        d["tests"][0]["clients"][0][1] = 0
        with self.assertRaises(ValueError):
            validate(d, d["model"], "normal", d["levels"])

    def test_evidence(self):
        data = analyze()
        self.assertEqual(read("summary"), json.loads(json.dumps(data)))
        for m in data["models"].values():
            self.assertLessEqual(m["cal"]["four"]["fp"], m["cal"]["fixed"]["fp"])
            self.assertEqual(m["cal"]["four"]["fn"], m["cal"]["fixed"]["fn"])
            for cohort in ("A", "B", "C"):
                self.assertEqual(m[cohort]["unique"], 72 if cohort == "C" else 32)
                for row in m[cohort]["trial"].values():
                    x = row["all"]
                    self.assertEqual(x["n"], 72)
                    self.assertEqual(x["diff"], x["fn"] + x["retry_diff"])
                    self.assertTrue(1 < x["concurrent"] <= 32)
                for arm in m[cohort]["offline"].values():
                    self.assertLessEqual(arm["fp"], m[cohort]["offline"]["fixed"]["fp"])
