"""Algebra and trace checks for the operator experiments."""

import json
import math
import random
import unittest

from examples.kv_audit import OUT, analyze, ci, sign_test


def norm(x):
    return math.sqrt(sum(a * a for a in x))


def rms(x):
    scale = math.sqrt(1e-6 + norm(x) ** 2 / len(x))
    return [v / scale for v in x]


def softmax(x):
    exp = [math.exp(a - max(x)) for a in x]
    return [v / sum(exp) for v in exp]


def silu(t):
    return t / (1 + math.exp(-t))


class OperatorTests(unittest.TestCase):
    def test_segment_and_product(self):
        rng = random.Random(91)
        for _ in range(500):
            x, y, u, v = [[rng.uniform(-9, 9) for _ in range(7)] for _ in range(4)]
            delta = [b - a for a, b in zip(x, y)]
            f = max(0, min(1, -sum(a * b for a, b in zip(x, delta)) / norm(delta) ** 2))
            lo = norm([a + f * b for a, b in zip(x, delta)])
            self.assertLessEqual(
                math.dist(rms(x), rms(y)),
                norm(delta) / math.sqrt(1e-6 + lo**2 / 7) + 1e-10,
            )
            lhs = math.dist(
                [silu(a) * b for a, b in zip(x, u)], [silu(a) * b for a, b in zip(y, v)]
            )
            rhs = (1 + 1 / math.e) * max(map(abs, v)) * norm(delta) + max(
                abs(silu(a)) for a in x
            ) * math.dist(u, v)
            self.assertLessEqual(lhs, rhs + 1e-10)
            variation = sum(abs(a - b) for a, b in zip(softmax(x), softmax(y))) / 2
            self.assertLessEqual(
                variation, min(1, (max(delta) - min(delta)) / 4) + 1e-10
            )

    def test_pairing(self):
        self.assertEqual(sign_test([0, 0]), 1)
        self.assertEqual(sign_test([1, 1, 1, 1]), 0.125)
        self.assertEqual(ci([(1, 2), (2, 4)], True), [-50] * 3)

    def test_archive(self):
        data = analyze()
        self.assertEqual(
            data, json.loads((OUT / "summary.json").read_text(encoding="utf8"))
        )
        for model in data["grid"].values():
            for arm in ("adaptive", "first", "blind", "suffix", "bi_hot"):
                r = model[arm]
                self.assertEqual(
                    len(r["bad"]),
                    len(model["hot"]["bad"]) - len(r["fixed"]) + len(r["induced"]),
                )
                self.assertEqual(len(r["bad"]), sum(r["by_grid"]))
        for c in data["operator"]:
            self.assertEqual(c["hot"]["flip"], 26)
            self.assertEqual(c["sham"], c["hot"])
            self.assertIsNone(c["cold"]["first"])
