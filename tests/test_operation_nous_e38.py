"""Acceptance checks for bounded inquiry and abstention."""
import unittest

from experiments.operation_logos_e36 import Evidence
from experiments.operation_nous_e38 import (
    BUDGET, SIZE, ROUNDS, REGIMES, POLICIES, evaluate, inquire,
    fixture, simulate, metrics, report,
)


class NousTests(unittest.TestCase):
    def test_support_is_not_duplicate_count(self):
        a = Evidence(2, 0, 0, 0)
        b = Evidence(2, 1, 0, 0)
        c = Evidence(2, 2, 0, 1)
        self.assertFalse(evaluate((a, a, c), (0, 1, 2), 2)[-1])
        self.assertTrue(evaluate((a, b, c), (0, 1, 2), 2)[-1])
        old = Evidence(0, 1, 0, 0)
        self.assertFalse(evaluate((a, old), (0, 1, 2), 2)[-1])
        with self.assertRaises(ValueError):
            evaluate((a,), (0, 1, 2), 1)
        # Two distinct but correlated wrong observations can still agree.
        self.assertEqual(evaluate((a, b), (0, 1, 2), 2)[0], 0)

    def test_inquiry_and_abstention(self):
        def run(policy, values, peer_value=None):
            samples = iter(Evidence(3, 0, j, v) for j, v in enumerate(values))
            calls = []
            def local():
                calls.append("local")
                return next(samples)
            def peer(n):
                calls.append("peer" + str(n))
                return None if peer_value is None else Evidence(2, 1, 0, peer_value)
            row = inquire((0, 1, 2), 3, policy, None, local, peer)
            self.assertEqual(tuple(calls), row["actions"])
            self.assertEqual(len(calls), row["cost"])
            self.assertLessEqual(len(calls), BUDGET)
            return row
        agreement = run("active_selective", (1,), 1)
        self.assertEqual(agreement["actions"], ("local", "peer0"))
        self.assertEqual(agreement["decision"], 1)
        contradiction = run("active_selective", (0, 2), 1)
        self.assertIsNone(contradiction["decision"])
        self.assertEqual(contradiction["actions"], ("local", "peer0", "local"))
        forced = run("active_forced", (0, 2), 1)
        self.assertEqual(forced["decision"], 0)
        self.assertEqual(forced["packets"], contradiction["packets"])
        missing = run("active_selective", (2, 2))
        self.assertEqual(missing["decision"], 2)
        self.assertEqual(missing["cost"], 3)

    def test_replay_budget_and_matched_abstention(self):
        for regime in REGIMES:
            world = fixture(7, regime)
            for policy in POLICIES:
                trace = simulate(world, policy)
                self.assertEqual(trace, simulate(world, policy))
                self.assertEqual(len(trace["events"]), SIZE * ROUNDS)
                memory = (None,) * SIZE
                for tick, (truth, samples, orders) in enumerate(world):
                    batch = trace["events"][tick * SIZE:(tick + 1) * SIZE]
                    for i, e in enumerate(batch):
                        self.assertEqual(e["actual"], truth[i])
                        self.assertEqual(e["cost"], len(e["actions"]))
                        self.assertTrue(1 <= e["cost"] <= BUDGET)
                        if policy.startswith("local") or policy == "peer_fixed":
                            self.assertEqual(e["cost"], BUDGET)
                        source = iter(samples[i])
                        peers = ((i - 1) % SIZE, (i + 1) % SIZE)
                        replay = inquire(orders[i], tick, policy, memory[i],
                                         lambda: next(source), lambda n: memory[peers[n]])
                        self.assertEqual({k: e[k] for k in replay}, replay)
                        self.assertEqual(e["correct"], int(e["decision"] == truth[i]))
                        self.assertEqual(e["wrong"], int(e["decision"] is not None and
                                                         e["decision"] != truth[i]))
                        self.assertEqual(e["net"], 3 * e["correct"] - 3 * e["wrong"] - e["cost"])
                        if policy.endswith("selective"):
                            self.assertEqual(e["decision"] is not None, e["supported"])
                    memory = tuple(e["selected"] for e in batch)
                self.assertEqual(trace["final"], memory)
            for a, b in (("active_forced", "active_selective"), ("local", "local_selective")):
                forced, selective = simulate(world, a), simulate(world, b)
                for x, y in zip(forced["events"], selective["events"]):
                    for key in ("actions", "packets", "scores", "supported", "selected", "cost"):
                        self.assertEqual(x[key], y[key])
                    if y["decision"] is not None:
                        self.assertEqual(x["decision"], y["decision"])
                self.assertEqual(forced["final"], selective["final"])

    def test_metrics_and_bounds(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(len(result["rows"]), 20)
        self.assertEqual(len(result["paired"]), 4)
        for policy in POLICIES:
            row = metrics(simulate(fixture(9, "correlated"), policy))
            self.assertAlmostEqual(row["correct_rate"] + row["wrong_rate"], row["coverage"])
            self.assertTrue(1 <= row["mean_cost"] <= BUDGET)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            simulate(fixture(1, "stable"), "invalid")
