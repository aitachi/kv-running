"""Decision study regressions, without torch or model weights."""

import unittest
from copy import deepcopy

from examples.decision_audit import analyze, read, verify_event


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = analyze()

    def test_archive(self):
        self.assertEqual(self.data, read("summary"))
        self.assertEqual(sum(x["legacy"]["old_false"] for x in self.data.values()), 124)
        self.assertEqual(sum(x["legacy"]["drift"] for x in self.data.values()), 0)
        self.assertEqual(sum(x["react"]["drift"] for x in self.data.values()), 0)

    def test_rival_is_cold_despite_positive_sign(self):
        failures = [f for x in self.data.values() for f in x["trace"]["failures"]]
        self.assertEqual(len(failures), 8)
        for f in failures:
            e = f["event"]
            self.assertEqual(e[3], f["cold"])
            self.assertEqual(e[2], f["hot"])
            self.assertGreater(e[5], e[6])
            self.assertEqual(e[7], e[2])

    def test_corrupt_sign(self):
        a = read("7b-std")
        row = next(r for r in a["rows"] if r["local"]["events"])
        e = deepcopy(row["local"]["events"][0])
        e[5] = -e[5]
        with self.assertRaises(ValueError):
            verify_event(e, row["local"], a["tau"])

    def test_replay_trigger(self):
        for m in self.data:
            for r in read(m + "-react")["rows"]:
                v = r["local"]
                self.assertEqual(any(e[2] != e[7] for e in v["events"]), "replay" in v)

    def test_ladder(self):
        rows = read("oracle")["rows"]
        self.assertEqual(sum(sum(r["levels"].values()) for r in rows), 640)
        for row in rows:
            self.assertEqual(set(row["levels"]), {"0", "32", "64"})
