"""Acceptance controls for Operation Aletheia."""
import unittest

from experiments.operation_logos_e36 import Evidence, simulate as logos_simulate
from experiments.operation_aletheia_e37 import (
    BUDGET, SIZE, ROUNDS, POLICIES, REGIMES, fixture, resolve, simulate, metrics, report,
)


class AletheiaTests(unittest.TestCase):
    def test_expiration_and_freshness(self):
        old = tuple(Evidence(0, i, 0, 0) for i in range(3))
        new = Evidence(4, 3, 0, 1)
        packets = old + (new,)
        self.assertEqual(resolve(packets, (0, 1, 2), 4, "peer_unique")[0], 0)
        result = resolve(packets, (0, 1, 2), 4, "peer_fresh")
        self.assertEqual(result[:3], (1, new, (new,)))
        self.assertEqual(result[4], ("0", "4", "0"))
        with self.assertRaises(ValueError):
            resolve(old, (0, 1, 2), 4, "peer_fresh")
        with self.assertRaises(ValueError):
            resolve((new,), (0, 1, 2), 3, "peer_fresh")

    def test_grouped_weight_counterexample(self):
        burst = tuple(Evidence(3, i, 0, 0) for i in range(3))
        other = (Evidence(2, 3, 0, 1), Evidence(4, 4, 0, 1))
        packets = burst + other
        self.assertEqual(resolve(packets, (0, 1, 2), 4, "peer_fresh")[4], ("9", "6", "0"))
        grouped = resolve(packets, (0, 1, 2), 4, "peer_grouped")
        self.assertEqual(grouped[0], 1)
        self.assertEqual(grouped[4], ("3", "6", "0"))
        self.assertEqual(grouped, resolve(packets + (burst[0],), (0, 1, 2), 4, "peer_grouped"))
        # Grouping also suppresses legitimate simultaneous corroboration.
        correct = tuple(Evidence(3, i, 0, 1) for i in range(3))
        wrong = (Evidence(2, 3, 0, 0), Evidence(4, 4, 0, 0))
        self.assertEqual(resolve(correct + wrong, (0, 1, 2), 4, "peer_fresh")[0], 1)
        self.assertEqual(resolve(correct + wrong, (0, 1, 2), 4, "peer_grouped")[0], 0)

    def test_conflicting_identity(self):
        a = Evidence(1, 0, 0, 0)
        b = Evidence(1, 0, 0, 1)
        c = Evidence(1, 1, 0, 2)
        for policy in POLICIES:
            result = resolve((a, b, c), (0, 1, 2), 1, policy)
            self.assertEqual(result[:4], (2, c, (c,), (a.identity,)))
            with self.assertRaises(ValueError):
                resolve((a, b), (0, 1, 2), 1, policy)

    def test_matched_replay_cost_and_baselines(self):
        for regime in REGIMES:
            world = fixture(7, regime)
            for policy in POLICIES:
                trace = simulate(world, policy)
                self.assertEqual(trace, simulate(world, policy))
                self.assertEqual(len(trace["events"]), SIZE * ROUNDS)
                memory = (None,) * SIZE
                for tick, (actual, samples, orders) in enumerate(world):
                    batch = trace["events"][tick * SIZE:(tick + 1) * SIZE]
                    for i, e in enumerate(batch):
                        peers = ((i - 1) % SIZE, (i + 1) % SIZE) if policy.startswith("peer") else ()
                        own = (memory[i],) if policy != "local" and memory[i] is not None else ()
                        received = tuple(memory[p] for p in peers if memory[p] is not None)
                        local = samples[i][:BUDGET - len(peers)]
                        self.assertEqual(e["packets"], own + received + local)
                        self.assertEqual(e["cost"], len(local) + len(peers))
                        self.assertEqual(e["cost"], BUDGET)
                        self.assertEqual(e["actual"], actual[i])
                        self.assertEqual(e["correct"], int(e["claim"] == actual[i]))
                        self.assertEqual((e["claim"], e["selected"], e["eligible"],
                                          e["conflicts"], e["scores"]),
                                         resolve(e["packets"], orders[i], tick, policy))
                        self.assertIn(e["selected"], e["eligible"])
                        if policy in ("peer_fresh", "peer_grouped"):
                            self.assertTrue(all(0 <= tick - p.tick < 4 for p in e["eligible"]))
                            self.assertEqual(e["expired"], len({p.identity for p in e["packets"]
                                                               if tick - p.tick >= 4}))
                    memory = tuple(e["selected"] for e in batch)
                self.assertEqual(trace["final"], memory)
                if policy in ("local", "self_memory", "peer_unique"):
                    baseline = logos_simulate(world, policy)
                    self.assertEqual([e["claim"] for e in trace["events"]],
                                     [e["claim"] for e in baseline["events"]])
                    self.assertEqual(trace["final"], baseline["final"])
                self.assertEqual(metrics(trace)["mean_cost"], BUDGET)
            self.assertEqual(world, fixture(7, regime))

    def test_report_bounds(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(len(result["rows"]), 20)
        self.assertEqual(len(result["paired"]), 4)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            simulate(fixture(1, "stable"), "invalid")
