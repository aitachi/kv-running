import unittest

from examples.guard_transfer22 import read, report, serving, transfer


class TransferTest(unittest.TestCase):
    def test_quantized_hook_count(self):
        s = read("od7")
        s["rows"][0]["arms"]["o+down"]["visits"] -= 1
        with self.assertRaises(ValueError):
            transfer(s, read("dir7"))

    def test_cold_reference(self):
        s = read("od7")
        s["rows"][-1]["cold"]["ids"][0][0] = -1
        with self.assertRaises(ValueError):
            transfer(s, read("dir7"))

    def test_bad_patch(self):
        s = read("serve22-s")
        next(r for r in s["rows"] if r["arm"] == "od")["drafts"][1]["draft"][
            "patches"
        ] = 0
        with self.assertRaises(ValueError):
            serving(s)

    def test_counts(self):
        a = report()
        self.assertEqual(a, read("transfer22"))
        for group in [a["awq"], *a["service"].values()]:
            before = set(group["native"]["errors"])
            for x in group.values():
                self.assertEqual(
                    set(x["errors"]), before - set(x["fixed"]) | set(x["introduced"])
                )
        self.assertEqual(
            sum(x["n"] for x in a["awq"]["native"]["lengths"].values()), 96
        )
