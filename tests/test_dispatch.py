import itertools
import unittest

from examples.guard_direction import fit_lanes, scores
from examples.guard_dispatch import (
    alarm,
    direction,
    historical,
    read,
    service,
    summary,
    trial,
)
from examples.guard_queue import slack


class Dispatch(unittest.TestCase):
    def test_strict(self):
        self.assertTrue(alarm("envelope", [1, 2, 2], None, [0.5, 0, 0], 1))
        self.assertTrue(alarm("envelope", [1, 2, 2], None, [0.2, 0, 2], 1))
        self.assertFalse(alarm("envelope", [1, 2, 2], None, [0.25, 0.25, 1], 1))

    def test_tail(self):
        self.assertEqual(scores([1, 2, 0.5], 2), [1, 2, 0.5])
        self.assertEqual(scores([0, 0, 0], 1), [0, 0, 0])

    def test_nonpreemptible(self):
        h = [{"start": 5, "ready": 205}]
        self.assertIsNone(slack(None, h))
        self.assertLess(slack(50, h), 0)
        self.assertGreater(slack(700, h), 0)

    def test_calibration(self):
        a = read("dir-q")
        a["thresholds"][2] += 1
        with self.assertRaises(ValueError):
            direction(a, "wide")

    def test_accept_wrong_bounded_decision(self):
        a = read("dir-q")
        r = next(r for r in a["rows"] if r.get("arm") == "envelope")
        r["batch"][0]["retry"] = None
        with self.assertRaises(ValueError):
            direction(a, "wide")

    def test_historical(self):
        self.assertEqual(historical()["positive"], 5)

    def test_ledger(self):
        self.assertEqual(summary(), read("summary"))

    def test_queue_corrupt(self):
        a = read("queue")
        r = next(x for x in a["rows"] if x["retries"])
        r["retries"][0]["wait"][0] = -1
        with self.assertRaises(ValueError):
            service(a)

    def test_padding(self):
        a = read("queue")
        r = next(x for x in a["rows"] if x["retries"])
        r["retries"][0]["call"]["ids"].pop()
        with self.assertRaises(ValueError):
            service(a)

    def test_strict_rank(self):
        for v in itertools.product((0.0, 0.5, 1.0), repeat=5):
            over = [x > max(v[:i] + v[i + 1 :]) for i, x in enumerate(v)]
            self.assertLessEqual(sum(over), 1)

    def test_reference_flip(self):
        src = read("dir-s")
        arm = next(r for r in src["rows"] if r.get("arm") == "native")
        arm["batch"][0]["draft"]["ids"][0][0] = -1
        with self.assertRaises(ValueError):
            direction(src, "small")

    def test_strata_frozen(self):
        first = read("dir-q")
        limits = fit_lanes(first)
        for x in first["rows"][56:]:
            x.clear()
        self.assertEqual(limits, fit_lanes(first))
        self.assertEqual(limits, read("tail")["limits"])

    def test_tampered_client(self):
        a = read("short")
        r = next(x for x in a["rows"] if x["arm"] == "p700")
        r["final"][0][0] = -1
        with self.assertRaises(ValueError):
            service(a)

    def test_late_reply(self):
        a = read("queue")
        r = next(x for x in a["rows"] if x["retries"])
        idx = r["retries"][0]["jobs"][0]
        r["clients"][idx][1] = r["retries"][0]["start"] - 0.01
        with self.assertRaises(ValueError):
            service(a)

    def test_trial_is_frozen(self):
        a = read("trial")
        a["limits"]["256-1"] += 0.02
        with self.assertRaises(ValueError):
            trial(a, read("dir-q"))

    def test_trial_recovery(self):
        a = read("trial")
        r = next(
            row for row in a["rows"] if row["arm"] == "pooled" and row.get("retry")
        )
        r["retry"] = None
        with self.assertRaises(ValueError):
            trial(a, read("dir-q"))
