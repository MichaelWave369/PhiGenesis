"""Acceptance checks for E3.4 matched-budget adaptive trust."""
import unittest

from experiments.operation_gnosis_e34 import (
    BUDGETS, POLICIES, DRIFT, decide, fixture, metrics, order_for, plan, report, simulate,
)


class GnosisTests(unittest.TestCase):
    def test_pure_decision_and_budget(self):
        for budget in BUDGETS:
            for retrieve in (False, True):
                if retrieve and not budget:
                    continue
                for verify in (False, True):
                    for actual in range(3):
                        calls = []
                        def prior():
                            calls.append("retrieve")
                            return 2
                        def probe(candidate):
                            calls.append(candidate)
                            return candidate == actual
                        chosen, inherited, probes = decide(
                            (0, 1, 2), budget, retrieve, verify, prior, probe)
                        self.assertLessEqual(len(calls), budget)
                        self.assertEqual(calls.count("retrieve"), int(retrieve))
                        self.assertEqual(inherited, 2 if retrieve else None)
                        self.assertEqual(len(calls), int(retrieve) + len(probes))
                        self.assertTrue(all(hit == (c == actual) for c, hit in probes))
                        if verify and budget - int(retrieve) >= 2:
                            self.assertEqual(chosen, actual)

    def test_adaptive_policy_branches(self):
        self.assertEqual(plan("adaptive", 2, (0, 0), 1), (True, True))
        self.assertEqual(plan("adaptive", 2, (2, 2), 4), (True, False))
        self.assertEqual(plan("adaptive", 2, (0, 2), 4), (False, True))
        self.assertEqual(plan("adaptive", 2, (0, 2), 3), (True, True))
        self.assertEqual(plan("adaptive", 2, (1, 2), 4), (True, True))
        self.assertEqual(plan("adaptive", 0, (2, 2), 4), (False, True))

    def test_matched_fixtures_replay_and_accounting(self):
        for drift in DRIFT:
            world = fixture(7, drift)
            for budget in BUDGETS:
                for policy in POLICIES:
                    trace = simulate(world, 7, policy, budget)
                    self.assertEqual(trace, simulate(world, 7, policy, budget))
                    claims = {0: trace["root_claim"]}
                    histories = {0: (0, 0)}
                    for e, truth in zip(trace["events"], world[1:]):
                        node, parent = e["node"], e["parent"]
                        self.assertEqual(e["actual"], truth[2])
                        self.assertEqual(e["order"], order_for(7, node))
                        self.assertEqual(e["history"], histories[parent])
                        self.assertEqual(e["prior"], claims[parent] if e["retrieve"] else None)
                        self.assertEqual((e["retrieve"], e["verify"]),
                                         plan(policy, budget, histories[parent], e["depth"]))
                        self.assertLessEqual(e["cost"], budget)
                        self.assertEqual(e["cost"], int(e["retrieve"]) + len(e["probes"]))
                        hits, audits = histories[parent]
                        for candidate, hit in e["probes"]:
                            self.assertEqual(hit, candidate == truth[2])
                            if candidate == e["prior"]:
                                hits += int(hit)
                                audits += 1
                        self.assertEqual(e["history_after"], (hits, audits))
                        self.assertEqual(e["net"], 3 * int(e["claim"] == truth[2]) - e["cost"])
                        claims[node] = e["claim"]
                        histories[node] = (hits, audits)

    def test_controls(self):
        stable, changed = fixture(5, 0), fixture(5, 9)
        self.assertEqual(metrics(simulate(stable, 5, "trust", 1))["accuracy"], 1)
        self.assertEqual(metrics(simulate(changed, 5, "trust", 1))["accuracy_by_depth"][0], 0)
        for world in (stable, changed):
            self.assertEqual(metrics(simulate(world, 5, "independent", 2))["accuracy"], 1)
            self.assertEqual(metrics(simulate(world, 5, "verify", 3))["accuracy"], 1)
            for policy in POLICIES:
                self.assertEqual(simulate(world, 5, policy, 0)["events"],
                                 simulate(world, 5, "independent", 0)["events"])

    def test_report_limits(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(len(result["rows"]), 64)
        self.assertEqual(len(result["paired"]), 16)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            simulate(fixture(1, 0), 1, "invalid", 2)
        with self.assertRaises(ValueError):
            plan("adaptive", 4, (0, 0), 1)
