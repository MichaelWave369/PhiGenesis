"""Acceptance tests for E3.3 Operation Sophia."""
import unittest

from experiments.operation_sophia_e33 import (
    MODES, DRIFT, BUDGETS, CHANNELS, choose, fixture, simulate, metrics, report,
)


class SophiaTests(unittest.TestCase):
    def test_tree_and_matched_environment(self):
        for drift in DRIFT:
            world = fixture(17, drift)
            self.assertEqual(world, fixture(17, drift))
            self.assertEqual(len(world), 121)
            for i, (parent, depth, truth) in enumerate(world[1:], 1):
                self.assertEqual(parent, (i - 1) // 3)
                self.assertEqual(depth, world[parent][1] + 1)
                if drift == 0:
                    self.assertEqual(truth, world[parent][2])
                if drift == 9:
                    self.assertNotEqual(truth, world[parent][2])
            for mode in MODES:
                t = simulate(world, mode, 2)
                self.assertEqual(t, simulate(world, mode, 2))
                self.assertEqual([e["actual"] for e in t["events"]],
                                 [n[2] for n in world[1:]])

    def test_exhaustive_policy_and_probe_limit(self):
        for actual in CHANNELS:
            for prior in (None, *CHANNELS):
                for budget in BUDGETS:
                    chosen, evidence = choose(prior, budget, lambda c: c == actual)
                    self.assertLessEqual(len(evidence), budget)
                    self.assertEqual(len({c for c, _ in evidence}), len(evidence))
                    self.assertTrue(all(hit == (c == actual) for c, hit in evidence))
                    if budget >= 2:
                        self.assertEqual(chosen, actual)

    def test_provenance_and_cost_ledger(self):
        world = fixture(3, 6)
        for mode in MODES:
            for budget in BUDGETS:
                trace = simulate(world, mode, budget)
                records = {0: trace["root_claim"]}
                for e in trace["events"]:
                    visible = mode == "preserved" or (mode == "recoverable" and budget > 0)
                    self.assertEqual(e["prior"], records[e["parent"]] if visible else None)
                    self.assertEqual(e["source"], e["parent"] if visible else None)
                    self.assertEqual(e["retrieval"], int(mode == "recoverable" and visible))
                    self.assertEqual(e["transfer"], int(mode == "preserved"))
                    self.assertLessEqual(len(e["probes"]) + e["retrieval"], budget)
                    self.assertEqual(e["cost"], len(e["probes"]) + e["retrieval"] + e["transfer"])
                    self.assertEqual(e["correct"], int(e["claim"] == e["actual"]))
                    self.assertEqual(e["net"], 3 * e["correct"] - e["cost"])
                    records[e["node"]] = e["claim"]

    def test_counterhypothesis_and_controls(self):
        stable, changed = fixture(1, 0), fixture(1, 9)
        self.assertEqual(metrics(simulate(stable, "preserved", 0))["accuracy"], 1)
        drifted = metrics(simulate(changed, "preserved", 0))
        self.assertEqual(drifted["accuracy_by_depth"][0], 0)
        self.assertLess(drifted["accuracy"], 1)
        for world in (stable, changed):
            self.assertEqual(metrics(simulate(world, "forgotten", 2))["accuracy"], 1)
            self.assertEqual(metrics(simulate(world, "recoverable", 3))["accuracy"], 1)
            self.assertEqual(metrics(simulate(world, "preserved", 2))["accuracy"], 1)

    def test_report_and_limits(self):
        result = report(1)
        self.assertEqual(len(result["rows"]), 48)
        self.assertEqual(len(result["paired"]), 16)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(result["descendants"], 120)
        with self.assertRaises(ValueError):
            report(91)
        with self.assertRaises(ValueError):
            fixture(1, 4)
        with self.assertRaises(ValueError):
            simulate(fixture(1, 0), "forgotten", -1)
