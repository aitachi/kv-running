"""Verify audit logic offline, including threshold boundary and cache isolation."""

import gzip
import hashlib
import json
import unittest
from pathlib import Path

from examples.guard_audit import audit_call, load, summary
from examples.guard_bound import calibrate
from examples.guard_run import run_one


class Guard(unittest.TestCase):
    def test_traces(self):
        self.assertEqual(summary(), load("summary"))

    def test_archive(self):
        d = Path(__file__).resolve().parents[1] / "results/guard"
        for f, h in load("environment")["sha256"].items():
            self.assertEqual(hashlib.sha256((d / f).read_bytes()).hexdigest(), h)

    def test_local_blobs(self):
        for k in ("small", "wide", "fresh-small", "fresh-wide", "qa"):
            p = Path("build/guard-" + k + ".gz")
            if not p.exists():
                self.skipTest("requires locally built token archive")
            b = gzip.decompress(p.read_bytes())
            self.assertEqual(hashlib.sha256(b).hexdigest(), load(k)["sha256"])
            rows = json.loads(b)
            for j, r in enumerate(rows):
                h = r["l"] - r["s"]
                for i, t in enumerate(r["ps"]):
                    self.assertEqual(len(t), r["l"])
                    self.assertEqual(t[:h], rows[j - j % 4]["ps"][i][:h])
                    self.assertEqual(
                        4,
                        len(
                            {
                                tuple(q["ps"][i][h : h + 64])
                                for q in rows[j - j % 4 : j - j % 4 + 4]
                            }
                        ),
                    )

    def test_threshold(self):
        d = load("diag-wide")
        q = calibrate(d["rows"][:56], d["head_l1"])
        self.assertEqual(q["decision"], 1 / 64)
        self.assertGreater(q["joint"], q["decision"])
        with self.assertRaises(AssertionError):
            calibrate(d["rows"][:55], d["head_l1"])

    def test_reject_truncated_draft(self):
        row = load("engine-wide")["rows"]
        t = load("wide")["rows"]
        j = next(i for i, r in enumerate(row) if r["early"]["retry"])
        r = row[j]
        x = r["early"]
        audit_call(x, "early", t[j], r["native"]["final"])
        x["draft"]["steps"] += 1
        with self.assertRaises(ValueError):
            audit_call(x, "early", t[j], r["native"]["final"])

    def test_reject_partial_hits(self):
        rows = load("old")["rows"]
        t = load("../probes/inputs")["rows"][1]
        x = rows[1]["reuse"]
        x["retry"]["actual_hits"][0] += 64
        with self.assertRaises(ValueError):
            audit_call(x, "reuse", t, rows[1]["native"]["final"])

    def test_no_shadow_execution(self):
        calls = []

        def call(ps, tag, n, h, full, patch, record, watch):
            calls.append([h, record, watch])
            return {"ids": [[8] * n]}

        x = {"ps": [[]], "turn": 1, "l": 512, "s": 256}
        run_one(x, "adaptive", "group", call, {"active": {"512": [False]}, "limit": 0})
        self.assertEqual(calls, [[256, False, False]])
