"""CPU-only integrity tests for real-row runs and AWQ counterexamples."""

import unittest
from copy import deepcopy

from examples import lt_audit as a


class KernelStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = a.audit()

    def test_summary(self):
        self.assertEqual(self.data, a.read("summary"))

    def test_profiles(self):
        self.assertEqual(sum(self.data[m]["choices"] for m in a.MODELS), 34)
        for m in a.MODELS:
            x = self.data[m]
            self.assertFalse(x["old_errors"])
            self.assertEqual(x["bare"]["n"], 0)
            self.assertGreater(x["lt"], 0)
            self.assertGreater(x["padrows"], 0)
            self.assertLessEqual(x["verify"]["scratch"], 8388608)
            for k in ("old", "new"):
                v = x["verify"][k]
                self.assertEqual(v["steps"], v["equal_hidden"])
                self.assertEqual(v["steps"], v["equal_scores"])

    def test_split(self):
        prior_ids = {
            int(t[5:])
            for r in a.prior("q05-std")["rows"]
            for t in r["keys"]
            if t.startswith("math-")
        }
        for m in a.MODELS:
            rows = a.read(m + "-rank")["rows"]
            self.assertFalse(prior_ids.intersection(j for r in rows for j in r["keys"]))
            self.assertEqual(
                {(r["l"], r["s"]) for r in rows}, {(512, 256), (2048, 320)}
            )
            self.assertEqual([r["idx"] for r in rows], list(range(179)))
            self.assertEqual(self.data[m]["rank"]["test"]["long"], 35)

    def test_pairing(self):
        for m in a.MODELS:
            x = self.data[m]
            for key in ("http", "pairs"):
                if key not in x:
                    continue
                for k in ("hot", "bare"):
                    runs = x[key][k]["runs"]
                    self.assertEqual(len(runs), 2 if key == "http" else 12)
                    self.assertTrue(
                        all(
                            1 < r["concurrency"] <= 84 and r["p95"] >= r["p50"]
                            for r in runs
                        )
                    )
                    self.assertEqual(len({r["errors"] for r in runs}), 1)

    def test_awq(self):
        x = self.data["awq14"]
        self.assertEqual(x["hot"]["errors"], x["both"]["errors"])
        self.assertEqual(
            set(x["hot"]["errors"]), set(self.data["lane"]["hot"]["errors"])
        )
        self.assertGreater(self.data["awq32"]["offload_gib"], 0)

    def test_full_placement(self):
        wide = self.data["wide"]
        self.assertEqual(wide["hot"]["errors"], wide["compact"]["errors"])
        self.assertEqual(wide["lanes"]["n"], 0)
        self.assertEqual(wide["lanes"]["path"]["equal_hidden"], 3072)
        self.assertEqual(wide["lanes"]["path"]["equal_scores"], 3072)
        self.assertGreater(wide["lanes"]["peak"], wide["hot"]["peak"])

    def test_trace(self):
        rows = self.data["trace14"]
        self.assertTrue(
            all(r["cold_reproduced"] and r["read_reproduced"] for r in rows)
        )
        for phase, n in [("write", 14), ("read", 18)]:
            self.assertEqual(sum(x == "0.qkv" for r in rows for x in r[phase]), n)

    def test_counterexamples(self):
        for m in ["awq14", "awq32"]:
            f = self.data[m]["failures"]
            for x, y in zip(f[::2], f[1::2], strict=True):
                for t in ("key", "step", "cold_id", "other_id"):
                    self.assertEqual(x[t], y[t])

    def test_invalid_metrics(self):
        r = deepcopy(a.read("smol-verify")["rows"][0])
        r["paths"][0][0][0] = float("nan")
        with self.assertRaises(ValueError):
            a.metrics([r])
        r["paths"][0].clear()
        with self.assertRaises(ValueError):
            a.metrics([r])

    def test_wrong_cache_count(self):
        with self.assertRaises(ValueError):
            a.check({"ids": [[0] * 32], "hit": 127, "ms": 1, "peak": 1}, 1, 128)
