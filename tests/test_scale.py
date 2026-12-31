import itertools
import random
import unittest
from collections import Counter, deque

from examples.guard_dispatch import read
from examples.guard_queue import place
from examples.guard_scale import bracket, geometry, projection_audit, report, trace


class Position(unittest.TestCase):
    def test_capacity(self):
        for lanes in itertools.product(range(4), repeat=5):
            pending = deque((i * 4 + k, i, [i]) for i, k in enumerate(lanes))
            n = 0
            history = []
            while pending:
                batch, slots, ps = place(pending, True)
                n += 1
                self.assertEqual(len(set(slots)), len(batch))
                for item, slot in zip(batch, slots, strict=True):
                    self.assertEqual(item[0] % 4, slot)
                    self.assertEqual(ps[slot], item[2])
                    history.append(item[1])
            self.assertEqual(n, max(Counter(lanes).values()))
            self.assertEqual(sorted(history), list(range(len(lanes))))

    def test_compact_control(self):
        pending = deque([(3, 1, [7]), (7, 2, [8])])
        _, slots, ps = place(pending, False)
        self.assertEqual(slots, [0, 1])
        self.assertEqual(ps, [[7], [8], [7], [7]])

    def test_geometry(self):
        src = read("geometry7")
        src["rows"][0]["cases"]["4"]["ids"][0][0] = -1
        with self.assertRaises(ValueError):
            geometry(src, read("queue7"))

    def test_lane(self):
        src = read("lane7")
        r = next(r for r in src["rows"] if r["arm"] == "l700" and r["retries"])
        r["retries"][0]["slots"][0] += 1
        with self.assertRaises(ValueError):
            trace(src, read("queue7"))

    def test_partial_labels(self):
        rng = random.Random(3341)
        for _ in range(1000):
            feats = [
                [rng.random() * 4, rng.random() * 4 + 4, rng.random()]
                for _ in range(32)
            ]
            steps = [[rng.random() / 5, rng.random() / 5, rng.random()] for _ in feats]
            truth = any(
                g <= d * r + e or u <= t
                for (g, u, d), (r, e, t) in zip(feats, steps, strict=True)
            )
            low, high = bracket(
                feats,
                {
                    "end": 32,
                    "maxima": [max(col) for col in zip(*steps)],
                    "last": steps[-1],
                },
            )
            self.assertLessEqual(low, truth)
            self.assertLessEqual(truth, high)

    def test_projected_premises(self):
        raw = read("dir7")
        raw["projection"][0] += 1
        with self.assertRaises(ValueError):
            projection_audit(raw)

    def test_report(self):
        self.assertEqual(report(), read("scale"))
