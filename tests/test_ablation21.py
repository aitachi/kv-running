import unittest

from examples.guard_ablation21 import components, queues, read, report


class Ablation(unittest.TestCase):
    def test_intervention_activation(self):
        src = read("components")
        src["rows"][0]["arms"]["adaptive"]["visits"] -= 1
        with self.assertRaises(ValueError):
            components(src, read("trial"))

    def test_prior_alignment(self):
        src = read("components")
        src["rows"][0]["cold"]["ids"][0][0] = -1
        with self.assertRaises(ValueError):
            components(src, read("trial"))

    def test_threshold_order(self):
        with self.assertRaises(ValueError):
            queues(read("q32"), read("q64"))

    def test_model_pairing(self):
        with self.assertRaises(ValueError):
            queues(read("q64"), read("s32b"))

    def test_all_subsets(self):
        r = report()
        union = r["pairs"] | r["operators"]
        self.assertEqual(len(union), 16)
        for name, row in union.items():
            both = name == "lanes" or {"o", "down"} <= set(name.split("+"))
            self.assertEqual(not row["errors"], both)
        for name in ("native", "down", "lanes"):
            self.assertEqual(r["pairs"][name]["errors"], r["operators"][name]["errors"])

    def test_summary(self):
        r = report()
        self.assertEqual(r, read("ablation21"))
        baseline = set(r["component"]["native"]["errors"])
        for v in r["component"].values():
            self.assertEqual(
                set(v["errors"]), (baseline - set(v["fixed"])) | set(v["introduced"])
            )
