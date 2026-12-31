"""Verify finite-trace bounds against enumeration and reject oracle contamination."""

import itertools
import json
import unittest

from examples.guard_frontier import D, frontier, replay, summary


class Frontier(unittest.TestCase):
    def test_optima(self):
        for labels in itertools.product((False, True), repeat=5):
            events = list(zip([0, 0, 1, 1, 2], labels, strict=True))
            x = frontier(events)

            def cost(accepted, events=events):
                return (
                    sum(not b and g in accepted for g, b in events)
                    if all(g in accepted for g, b in events if b)
                    else 100
                )

            self.assertEqual(
                x["collision"],
                min(
                    cost({i for i in range(3) if (1 << i) & mask}) for mask in range(8)
                ),
            )
            self.assertEqual(x["fp"], min(cost(set(range(i))) for i in range(4)))

    def test_archive(self):
        self.assertEqual(summary(), json.loads((D / "summary.json").read_text()))

    def test_wrong_mask(self):
        src = json.loads((D / "oracle.json").read_text())
        src["positive_batches"].clear()
        with self.assertRaises(ValueError):
            replay(src)

    def test_omit_true_alarm(self):
        src = json.loads((D / "oracle.json").read_text())
        r = next(
            x
            for t in src["rows"]
            if t["arm"] == "oracle"
            for x in t["groups"]
            if x["retry"]
        )
        r["retry"] = None
        with self.assertRaises(ValueError):
            replay(src)
