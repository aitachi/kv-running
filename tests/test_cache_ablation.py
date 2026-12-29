"""Recheck the captured experiment without a GPU or server."""
import copy
import json
import unittest

from examples.cache_analysis import ROOT, first_difference, summarize, sweep_summary
from examples.cache_probe import prompt


def read(name):
    return json.loads((ROOT / f"{name}.json").read_text(encoding="utf8"))


class AblationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.off = read("off")
        cls.small = read("small")

    def test_first_token(self):
        self.assertEqual(first_difference([1, 2], [1, 3]), 1)
        self.assertIsNone(first_difference([1], [1]))
        self.assertEqual(prompt(6, 2).count("Preserve units"), 42)

    def test_held_constant(self):
        a = summarize(self.off, self.off)
        for group in a["stats"].values():
            self.assertEqual(group["local_changes"], 0)
            self.assertEqual(group["hit_pct"], 0)
        self.assertTrue(all(p["ids"][0] == 3555 for p in self.off["probes"]))

    def test_reproduces_original_disagreement(self):
        result = summarize(self.small, self.off)
        for r in result["rounds"]:
            self.assertEqual(r["tokens"], 11022)
            self.assertEqual(r["hits"], 6144 if r["policy"] == "B" else 0)
            self.assertEqual(r["control_diff"], [[6, 2, 0]] if r["policy"] == "B" else [])
        self.assertEqual(result["probes"]["0"], [[3555, 0.0]] * 3)
        self.assertEqual(result["probes"]["256"], [[18614, 0.0078125]] * 3)

    def test_reject_contaminated_samples(self):
        for field, value in [("cached", 64), ("ms", float("nan")), ("ids", []),
                             ("job", [1, 2]), ("tokens", 1)]:
            with self.subTest(field=field):
                data = copy.deepcopy(self.small)
                data["trials"][0]["rows"][0][field] = value
                self.assertRaises(ValueError, summarize, data, self.off)

    def test_reject_bad_counters_and_unmatched_baseline(self):
        data = copy.deepcopy(self.small)
        data["initial"]["time_to_first_token_seconds_count"] += 1
        self.assertRaises(ValueError, summarize, data, self.off)
        data = copy.deepcopy(self.small)
        data["target"][-1] += 1
        self.assertRaises(ValueError, summarize, data, self.off)
        data = copy.deepcopy(self.small)
        data["probes"][1]["cached"] = 0
        self.assertRaises(ValueError, summarize, data, self.off)

    def test_reject_incomplete_pairs(self):
        self.assertRaises(ValueError, sweep_summary, [])
        data = copy.deepcopy(self.small)
        data["trials"].pop()
        self.assertRaises(ValueError, summarize, data, self.off)


    def test_capacity_can_hide_disagreement(self):
        result = summarize(read("large"), self.off)
        for r in result["rounds"]:
            self.assertEqual(r["hits"], 6144)
            self.assertEqual(r["local_diff"], [])
            self.assertEqual(r["control_diff"], [[6, 2, 0]])

    def test_no_reuse_segment_control(self):
        chunked = read("chunked")
        for p in chunked["probes"]:
            self.assertEqual(p["cached"], 0)
            self.assertEqual(p["ids"], self.small["probes"][4]["ids"])
            self.assertNotEqual(p["ids"], self.off["probes"][0]["ids"])
        self.assertTrue(all(not r["cached"] for t in chunked["trials"] for r in t["rows"]))

    def test_length_sweep(self):
        rows = read("lengths")
        result = sweep_summary(rows)
        self.assertEqual(len(result), 6)
        self.assertEqual(result["256"]["differences"], list(range(6)))
        self.assertEqual(result["1920"]["differences"], [])
        rows[0]["warm"] = True
        self.assertRaises(ValueError, sweep_summary, rows)

    def test_invariant_probe(self):
        probes = read("invariant")["probes"]
        self.assertTrue(all(p["top"] == probes[0]["top"] for p in probes))
        self.assertEqual(probes[0]["ids"][0], 18614)

    def test_reference_precision(self):
        d = read("reference")
        self.assertEqual(self.small["target"], d["target"])
        self.assertEqual(len(d["rows"]), 10)
        for row in d["rows"]:
            self.assertEqual(row["layer_max_delta"][0], 0)
            if row["split"]:
                self.assertGreater(row["layer_max_delta"][1], 0)
            if row["dtype"] == "torch.float32":
                self.assertLess(row["max_logit_delta"], 0.00003)
                self.assertGreater(row["margin"], 0)

    def test_matched_invariant_controls(self):
        on, off = read("invariant"), read("invariant_off")
        for case in (on, off):
            comparison = summarize(case, off)
            self.assertTrue(all(not r["control_diff"] for r in comparison["rounds"]))
            self.assertTrue(all(p["top"] == off["probes"][0]["top"] for p in case["probes"]))
