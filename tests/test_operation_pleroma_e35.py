"""Acceptance tests for synchronous peer exchange."""
import unittest

from experiments.operation_pleroma_e35 import (
    SIZE, ROUNDS, BUDGETS, POLICIES, REGIMES,
    decide, fixture, metrics, plan, report, simulate,
)


class PleromaTests(unittest.TestCase):
    def test_matched_replay_and_environment(self):
        for regime in REGIMES:
            world = fixture(7, regime)
            self.assertEqual(world, fixture(7, regime))
            self.assertEqual(len(world), ROUNDS)
            for policy in POLICIES:
                trace = simulate(world, regime, policy, 2)
                self.assertEqual(trace, simulate(world, regime, policy, 2))
                self.assertEqual(len(trace["events"]), SIZE * ROUNDS)
                self.assertEqual([e["actual"] for e in trace["events"]],
                                 [x for actual, _ in world for x in actual])
            self.assertEqual(world, fixture(7, regime))

    def test_snapshot_and_ledger(self):
        for regime in REGIMES:
            world = fixture(3, regime)
            for policy in POLICIES:
                for budget in BUDGETS:
                    trace = simulate(world, regime, policy, budget)
                    claims = trace["initial"]
                    histories = [(0, 0)] * SIZE
                    for tick in range(ROUNDS):
                        batch = trace["events"][tick * SIZE:(tick + 1) * SIZE]
                        expected = tuple((c + 1) % 3 if regime == "misleading" and i in (0, 3, 6)
                                         else c for i, c in enumerate(claims))
                        for i, e in enumerate(batch):
                            self.assertEqual(e["snapshot"], expected)
                            self.assertEqual(e["history"], histories[i])
                            self.assertEqual((e["retrieve"], e["verify"]),
                                             plan(policy, budget, histories[i], tick))
                            self.assertEqual(e["prior"], expected[(i - 1) % SIZE]
                                             if e["retrieve"] else None)
                            self.assertEqual(e["peer"], (i - 1) % SIZE if e["retrieve"] else None)
                            self.assertEqual(e["cost"], int(e["retrieve"]) + len(e["probes"]))
                            self.assertLessEqual(e["cost"], budget)
                            self.assertEqual(e["correct"], int(e["claim"] == world[tick][0][i]))
                            self.assertEqual(e["net"], 3 * e["correct"] - e["cost"])
                            h, a = histories[i]
                            for candidate, hit in e["probes"]:
                                self.assertEqual(hit, candidate == world[tick][0][i])
                                if candidate == e["prior"]:
                                    h += int(hit)
                                    a += 1
                            self.assertEqual(e["history_after"], (h, a))
                        claims = tuple(e["claim"] for e in batch)
                        histories = [e["history_after"] for e in batch]
                    self.assertEqual(trace["final"], claims)

    def test_exhaustive_probe_control(self):
        for budget in BUDGETS:
            for actual in range(3):
                for prior in range(3):
                    for retrieve in (False, True):
                        calls = []
                        def get_peer():
                            calls.append("peer")
                            return prior
                        def probe(candidate):
                            calls.append(candidate)
                            return candidate == actual
                        chosen, p, evidence = decide((0, 1, 2), budget, retrieve,
                                                     True, get_peer, probe)
                        self.assertLessEqual(len(calls), budget)
                        self.assertEqual(calls.count("peer"), int(retrieve))
                        self.assertEqual(p, prior if retrieve else None)
                        self.assertEqual(len(calls), int(retrieve) + len(evidence))
                        if budget - int(retrieve) >= 2:
                            self.assertEqual(chosen, actual)

    def test_wrong_unanimity_and_revision(self):
        world = tuple(((1,) * SIZE, ((0, 1, 2),) * SIZE) for _ in range(ROUNDS))
        trust = metrics(simulate(world, "shared", "peer_trust", 3))
        verify = metrics(simulate(world, "shared", "peer_verify", 3))
        self.assertEqual(trust["accuracy"], 0)
        self.assertEqual(trust["wrong_unanimity_rounds"], ROUNDS)
        self.assertEqual(verify["accuracy"], 1)
        self.assertEqual(verify["wrong_unanimity_rounds"], 0)
        self.assertGreater(verify["revisions"], 0)
        for regime in REGIMES:
            world = fixture(11, regime)
            self.assertEqual(metrics(simulate(world, regime, "independent", 2))["accuracy"], 1)
            self.assertEqual(metrics(simulate(world, regime, "peer_verify", 3))["accuracy"], 1)

    def test_adaptation_and_report(self):
        self.assertEqual(plan("adaptive", 2, (0, 0), 1), (True, True))
        self.assertEqual(plan("adaptive", 2, (0, 9), 5), (False, True))
        self.assertEqual(plan("adaptive", 2, (0, 9), 6), (True, True))
        self.assertEqual(plan("adaptive", 2, (9, 9), 5), (True, True))
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(len(result["rows"]), 48)
        self.assertEqual(len(result["paired"]), 12)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            fixture(1, "invalid")
        with self.assertRaises(ValueError):
            simulate(fixture(1, "shared"), "shared", "invalid", 2)
