import itertools
import unittest

from examples.guard_followup import cover, frontier, read, report, stop
from examples.guard_scale import trace


class Frontier(unittest.TestCase):
    def test_union_not_box(self):
        pts = [(1, 2), (2, 1)]
        self.assertTrue(cover((0, 1), pts))
        self.assertTrue(cover((1, 2), pts))
        self.assertFalse(cover((2, 2), pts))
        self.assertFalse(cover((0, 0), []))

    def test_monotone(self):
        for name in ("dir-q", "dir7", "dir-s", "trial"):
            counts = (
                frontier(read(name))
                if name != "trial"
                else frontier(read("dir-q"), read("trial"))
            )
            for prefix in ("calibrated", "retrospective"):
                rows = [counts[prefix + str(i)] for i in (1, 2, 3)]
                for a, b in itertools.pairwise(rows):
                    self.assertGreaterEqual(a["triggered"], b["triggered"])
                    self.assertLessEqual(a["first_uncovered"], b["first_uncovered"])
            self.assertEqual(counts["retrospective3"]["first_uncovered"], 0)

    def test_stop(self):
        a = read("stop7")
        b = next(r for r in a["rows"] if r["arm"] == "early")
        b["batch"][0]["draft"]["steps"] += 1
        with self.assertRaises(ValueError):
            stop(a, read("dir7"))

    def test_new_cohort(self):
        a = read("audit7")
        with self.assertRaises(ValueError):
            trace(a, a, "hold")

    def test_recompute(self):
        self.assertEqual(report(), read("frontier20"))
