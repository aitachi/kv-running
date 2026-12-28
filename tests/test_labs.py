import json
import random
import unittest
from pathlib import Path

from examples.embodied_router import Observation, route
from examples.kv_cache_lab import ModelSpec, hierarchy_decision, paged_blocks
from examples.prefix_policy_lab import PrefixCache, replay, workload
from examples.vllm_service_lab import metric_value, ordering_trial, verify

RESULTS = Path(__file__).resolve().parents[1] / "results"


class CapacityTests(unittest.TestCase):
    def test_bytes(self):
        spec = ModelSpec(32, 8, 128)
        self.assertEqual(spec.total_mib(8192), 1024)
        self.assertEqual(spec.block_bytes, 2**21)

    def test_invalid(self):
        for x in (0, -1, True, 1.5):
            self.assertRaises(ValueError, ModelSpec, 1, x, 2)
            self.assertRaises(ValueError, paged_blocks, [], x)
        self.assertRaises(ValueError, paged_blocks, [-1], 16)
        self.assertRaises(ValueError, ModelSpec(1, 1, 1).total_mib, -1)

    def test_generator_and_precision(self):
        self.assertEqual(paged_blocks(iter([0, 16, 17, 2**60+1]), 16),
                         ([0, 1, 2, 2**56+1], [0, 0, 15, 15]))

    def test_cost(self):
        self.assertFalse(hierarchy_decision(2, 10**6, 1, 1)["worth_using"])
        self.assertTrue(hierarchy_decision(3, 10**6, 1, 1)["worth_using"])
        for x in (0, -1, float("inf"), float("nan")):
            self.assertRaises(ValueError, hierarchy_decision, 1, 10, x, 1)


class RouterTests(unittest.TestCase):
    def test_invalid_data(self):
        for x in (-1, float("nan"), float("inf"), None, True):
            self.assertEqual(route(Observation(.9, x, False, False))[0], "safe_fallback")
            self.assertEqual(route(Observation(x, 0, False, False))[0], "safe_fallback")
        self.assertEqual(route(Observation(.9, 1, "no", False))[0], "safe_fallback")

    def test_priority(self):
        obs = Observation(.75, 100, True, True)
        self.assertEqual(route(obs)[0], "long_tail_model")
        self.assertEqual(route(obs, .8)[0], "semantic_review")
        self.assertEqual(route(obs, .8, 99)[0], "safe_fallback")
        self.assertEqual(route(obs, max_age_ms=float("nan"))[0], "safe_fallback")


class CacheTests(unittest.TestCase):
    def test_isolation_and_boundaries(self):
        c = PrefixCache(8, 2)
        for prompt, expected in [([1, 2, 3, 4], 0), ([1, 2, 3, 4], 2),
                                 ([1, 2, 3, 4, 5], 4), ([0, 2, 3, 4, 5], 0)]:
            self.assertEqual(c.access(prompt), expected)
        self.assertEqual(c.access([1, 2, 3, 4, 5], "other"), 0)

    def test_invariants(self):
        rng = random.Random(7)
        for policy in ("protected", "lru", "aging"):
            c = PrefixCache(7, 2, policy)
            for _ in range(200):
                tokens = [rng.randrange(2) for _ in range(rng.randint(1, 22))]
                hits = c.access(tokens)
                self.assertLess(hits, len(tokens))
                self.assertLessEqual(len(c.children), 7)
                self.assertLessEqual(len(c.protected), c.limit)
                self.assertTrue(c.protected.keys() <= c.children.keys())
                for key, count in c.children.items():
                    if len(key) > 2:
                        self.assertIn(key[:-1], c.children)
                    self.assertEqual(count, sum(k[:-1] == key for k in c.children))

    def test_expiry(self):
        c = PrefixCache(4, 1, "aging")
        c.access([1, 2])
        c.access([1, 2])
        self.assertTrue(c.protected)
        for i in range(9):
            c.access([3+i])
        self.assertFalse(c.protected)

    def test_replay(self):
        rows = json.loads((RESULTS / "prefix_policy.json").read_text())
        self.assertEqual(len(rows), 180)
        for row in rows[::7]:
            result = replay(workload(row["workload"], row["seed"]), row["capacity"], row["policy"])
            self.assertEqual(result["hits"], row["hits"])


class ServiceTests(unittest.TestCase):
    def test_metrics(self):
        data = '# TYPE a counter\na_total{x="0"} 1e2 100\r\na{x="1"} 2\na_created 3'
        self.assertEqual(metric_value(data, "a"), 102)
        self.assertIsNone(metric_value(data, "missing"))

    def test_historical_runs(self):
        for name, valid in [("run1", False), ("run2", True)]:
            data = json.loads((RESULTS / f"vllm_service_results_{name}.json").read_text())
            args = [data[k] for k in ("first", "second", "prefix_cache_hits", "prefix_cache_queries")]
            if valid:
                verify(*args)
            else:
                self.assertRaises(ValueError, verify, *args)
            self.assertRaises(ValueError, verify, args[0], args[0], 0, 686)
            self.assertRaises(ValueError, verify, {}, args[1], 320, 686)

    def test_ordering(self):
        def send(prompt, max_tokens):
            return dict(text=prompt, elapsed_ms=1, usage=dict(prompt_tokens=50,
                        completion_tokens=max_tokens, prompt_tokens_details=dict(cached_tokens=0)))
        data = ordering_trial(send)
        self.assertEqual([t["elapsed_ms"] for t in data["trials"]], [36]*4)
        self.assertEqual(len(ordering_trial(send, 8)["trials"][0]["rows"]), 24)
        self.assertRaises(ValueError, ordering_trial, send, 0)
        self.assertEqual(data["trials"][1]["rows"][1]["job"], (0, 1))

    def test_ordering_rejects_output_change(self):
        counter = iter(range(200))

        def send(prompt, max_tokens):
            return dict(text=str(next(counter)), elapsed_ms=1, usage=dict(prompt_tokens=50,
                        completion_tokens=max_tokens, prompt_tokens_details=dict(cached_tokens=0)))
        trial = ordering_trial(send)
        self.assertFalse(trial["equal_text"])
        self.assertEqual(len(trial["mismatches"]), 108)


class ArtifactTests(unittest.TestCase):
    def test_int8_accounting(self):
        data = json.loads((RESULTS / "kv_int8.json").read_text())
        cases = set()
        for row in data["rows"]:
            cases.add(tuple(row[k] for k in ("length", "seed", "factor", "mode")))
            self.assertEqual(row["fp16_bytes"], 2 * 8 * row["length"] * 64 * 2)
            self.assertEqual(row["packed_bytes"] * 32, row["fp16_bytes"] * 17)
            for k in ("fp16_ms", "restore_sdpa_ms", "fused_ms"):
                self.assertGreater(row[k], 0)
        self.assertEqual(len(cases), 24)

    def test_ordering_evidence(self):
        for docs in (8, 12):
            data = json.loads((RESULTS / f"ordering_{docs}.json").read_text())
            sample = data["smoke"]
            verify(sample["first"], sample["second"], sample["prefix_cache_hits"],
                   sample["prefix_cache_queries"])
            self.assertEqual(data["equal_text"], not data.get("mismatches"))
            self.assertEqual([t["policy"] for t in data["trials"]],
                             ["interleaved", "grouped", "grouped", "interleaved"])
            for trial in data["trials"]:
                rows = trial["rows"]
                self.assertEqual(len(set(tuple(r["job"]) for r in rows)), docs * 3)
                self.assertEqual(trial["cached"], sum(r["cached"] for r in rows))
                self.assertEqual(trial["tokens"], sum(r["tokens"] for r in rows))
                self.assertAlmostEqual(trial["elapsed_ms"], sum(r["elapsed_ms"] for r in rows))
                self.assertTrue(all(r["cached"] == 0 for r in rows if r["job"][1] == 0))
