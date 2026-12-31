"""Reject incorrect denominators, unverified self swaps and missed retries."""

import gzip
import hashlib
import json
import unittest
from pathlib import Path

from examples.probe_audit import check_call, load, raw, summary, swaps
from examples.probe_run import attempt


class Probes(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(summary(), load("summary"))

    def test_checksums(self):
        root = Path(__file__).resolve().parents[1] / "results/probes"
        for f, digest in load("environment")["sha256"].items():
            self.assertEqual(
                hashlib.sha256((root / f).read_bytes()).hexdigest(), digest
            )

    def test_inputs(self):
        path = Path("build/probe-input.gz")
        if not path.exists():
            self.skipTest("local archive required")
        blob = gzip.decompress(path.read_bytes())
        meta = load("inputs")
        self.assertEqual(hashlib.sha256(blob).hexdigest(), meta["sha256"])
        for row, record in zip(json.loads(blob), meta["rows"], strict=True):
            ps = row.pop("ps")
            self.assertEqual(row, record)
            self.assertEqual(len(ps), len(row["keys"]))
            self.assertTrue(all(len(p) == row["l"] for p in ps))

    def test_swap_control(self):
        rows = raw("repair")
        rows[2]["distance"]["real"][0] = 1
        with self.assertRaises(ValueError):
            swaps(rows, raw("cross")[4])

    def test_minimum_gap(self):
        for k, gap, retry in (
            ("tie", 0, True),
            ("tie", 1 / 64, False),
            ("margin", 1 / 32, True),
            ("margin", 1 / 16, False),
        ):

            def call(ps, tag, n, h, full, *args, gap=gap):
                return {
                    "gap": gap if h else None,
                    "ids": [[1] * n],
                    "ms": 1,
                    "peak": 5,
                    "actual_hits": [h],
                    "hit": h,
                    "patches": 0,
                }

            t = {"keys": ["a"], "ps": [[]], "l": 512, "s": 256, "turn": 1}
            tag, x = attempt(call, t, k, 1, "start", 0)
            self.assertEqual(tag != "start", retry)
            self.assertEqual(check_call(k, x, t), (1 + retry, 5))
            x["retry"] = None if retry else x["draft"]
            with self.assertRaises(ValueError):
                check_call(k, x, t)
