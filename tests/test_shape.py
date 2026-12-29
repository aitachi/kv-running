"""Bounded exhaustive checks plus independently recomputed paired summaries."""

import itertools
import json
import math
import unittest
from collections import Counter

from examples.shape_analysis import DATA, MODELS, analyze, local, mismatch
from examples.shape_plan import build, plan
from examples.shape_queue import dispatch, jobs, windows


class ShapeTests(unittest.TestCase):
    def test_coverage_and_optimal_calls(self):
        # Explore every nonempty selection from three batches of three rows.
        tickets = list(itertools.product(range(3), repeat=2))
        for mask in range(1, 1 << len(tickets)):
            selected = [q for i, q in enumerate(tickets) if mask >> i & 1]
            for mode in ("full", "subset", "pack", "lane", "tight", "half"):
                groups = list(jobs(selected, mode, 3))
                self.assertEqual(
                    Counter(k for g in groups for k in g if k is not None),
                    Counter(selected),
                )
                if mode in ("full", "lane", "pack"):
                    self.assertTrue(all(len(g) == 3 for g in groups))
                if mode in ("full", "lane"):
                    self.assertTrue(
                        all(
                            q[1] == j
                            for g in groups
                            for j, q in enumerate(g)
                            if q is not None
                        )
                    )
                if mode == "lane":
                    self.assertEqual(
                        len(groups), max(Counter(q[1] for q in selected).values())
                    )
                if mode == "pack":
                    self.assertEqual(len(groups), math.ceil(len(selected) / 3))

    def test_padding(self):
        lengths = [1, 127, 128, 129, 255, 1536, 1537, 1731]
        for i in range(len(lengths)):
            for a in ("aligned", "bucket"):
                work = plan(lengths, [i], a)
                self.assertEqual(work[i], lengths[i])
                for x, y in zip(lengths, work):
                    self.assertTrue(0 < y <= x and (x - y) % 128 == 0)
                if a == "bucket":
                    self.assertGreaterEqual(sum(work), min(sum(lengths), 4096))
            ids = [[k] * l for k, l in enumerate(lengths)]
            for a in ("full", "subset", "aligned", "bucket", "slot"):
                seq, indices = build(ids, [i], a)
                self.assertEqual(seq[indices[0]], ids[i])

    def test_invalid(self):
        for bad in ([], [-1], [2], [0, 0], [1, 0]):
            self.assertRaises(ValueError, plan, [1, 4], bad, "subset")
        for bad in ([], [(0, 1), (0, 1)], [(1, -1)], [(0, 8)]):
            self.assertRaises(ValueError, list, jobs(bad, "pack"))
        self.assertRaises(ValueError, list, windows([], 0))
        self.assertEqual(mismatch([2, 3], [2, 3]), 0)
        self.assertEqual(mismatch([2, 3], [2, 3, 4]), 3)
        self.assertEqual(mismatch([2, 3], [2, 4]), 2)

    def test_release_times(self):
        q = [(2, 1), (2, 3), (4, 5)]
        self.assertEqual(dispatch(q, 0, 100, "ready"), (200, q[:2], 8))
        self.assertEqual(dispatch(q, 400, 100, "ready"), (400, q, 8))
        self.assertEqual(dispatch(q, 400, 100, "subset"), (400, q[:2], 2))
        self.assertEqual(dispatch(q, 0, 0, "ready"), (0, q, 8))
        self.assertRaises(ValueError, dispatch, q, 0, -1, "ready")

    def test_window_boundaries(self):
        batches = [{"early": {"retries": s}} for s in ([1], [], [2, 3], [], [0])]
        self.assertEqual(
            list(windows(batches, 2)),
            [(0, [(0, 1)]), (2, [(2, 2), (2, 3)]), (4, [(4, 0)])],
        )

    def test_frozen_triggers(self):
        for model, count in zip(MODELS, (5, 3)):
            x = local(model, False)
            self.assertEqual(x["subset"]["diffs"], [count, count])
            self.assertEqual(x["full"]["diffs"], [0, 0])

    def test_actual_replay_width(self):
        data = json.loads((DATA / "natural.json").read_text(encoding="utf8"))
        for w in data["windows"]:
            b = w["b"]
            n = len(w["tickets"])
            for a in ("pack", "lane", "full"):
                self.assertTrue(all(width == b for width, _ in w[a]["runs"]))
            self.assertEqual(len(w["pack"]["runs"]), math.ceil(n / b))
            rows = Counter(i for i, _ in w["tickets"])
            self.assertEqual(
                [width for width, _ in w["subset"]["runs"]], list(rows.values())
            )
            self.assertEqual(len(w["full"]["runs"]), len(rows))
            self.assertEqual(sum(width for width, _ in w["tight"]["runs"]), n)

    def test_archived_records(self):
        result = analyze()
        stored = json.loads((DATA / "summary.json").read_text(encoding="utf8"))
        self.assertEqual(json.loads(json.dumps(result)), stored)
        self.assertEqual(result["large"]["all"]["targets"], 104)
        self.assertEqual(result["natural"]["all"]["n"], 120)
        a = result["natural"]["all"]
        gate = next(x for x in result["gate_curve"] if x["tau"] == 1 / 64)
        self.assertEqual(gate["selected"], a["triggers"])
        self.assertEqual(gate["fn"], a["pack"]["missed"])
        self.assertEqual(gate["tp"] + gate["fn"], a["draft"]["diff"])
