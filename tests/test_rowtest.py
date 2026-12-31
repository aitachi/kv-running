import unittest

from examples.guard_match import rank
from examples.guard_quality import score
from examples.guard_rowaudit import clients, packed, read, summary, width


class RowTest(unittest.TestCase):
    def test_rank(self):
        self.assertEqual(rank(2, [1, 2, 2, 3]), 0.5)
        self.assertEqual(rank(2, [2, 1]), 0.75)

    def test_score(self):
        self.assertEqual(score("the CAT!", ["dog", "cat"]), 1)
        self.assertAlmostEqual(score("cat cat", ["cat"]), 2 / 3)

    def test_reproduce(self):
        self.assertEqual(summary(), read("summary"))

    def test_bad_selection(self):
        raw = read("http")
        x = next(
            x
            for r in raw["rows"]
            if r["arm"] == "rows"
            for x in r["groups"]
            if x["retry"]
        )
        x["selected"] = []
        with self.assertRaises(ValueError):
            clients(raw, read("rowqa"))

    def test_invalid_early_stop(self):
        raw = read("http")
        x = next(
            x
            for r in raw["rows"]
            if r["arm"] == "early"
            for x in r["groups"]
            if x["retry"]
        )
        x["draft"]["steps"] += 1
        with self.assertRaises(ValueError):
            clients(raw, read("rowqa"))

    def test_no_duplicate_job(self):
        src = read("packed")
        x = src["rows"][0]["jobs"]
        x[0] = x[1]
        with self.assertRaises(ValueError):
            packed(src, read("http"))

    def test_reference_integrity(self):
        src = read("width")
        src["rows"][0]["original"]["ids"][0][0] = -1
        with self.assertRaises(ValueError):
            width(read("http"), read("rowqa"), src)
