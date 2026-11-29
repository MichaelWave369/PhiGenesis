"""Acceptance checks for resource, inquiry and lineage accounting."""
import unittest

from experiments.operation_logos_e36 import Evidence
from experiments.operation_symbiosis_e42 import (
    SIZE, ROUNDS, BUDGET, CAPACITY, INITIAL, BOUNDARIES,
    POLICIES, LINEAGES, SUPPLY, REGIMES, reserve, inquiry, simulate,
    metrics, fixture, graph, report,
)


class SymbiosisTests(unittest.TestCase):
    def test_reservations(self):
        order = tuple(range(SIZE))
        for available in range(CAPACITY + 1):
            grants = reserve(available, order)
            self.assertEqual(sum(grants), min(available, SIZE * BUDGET))
            self.assertTrue(all(0 <= g <= BUDGET for g in grants))
            self.assertLessEqual(max(grants) - min(grants), 1)
        self.assertEqual(reserve(1, order)[0], 1)
        self.assertEqual(reserve(1, order[::-1])[-1], 1)
        with self.assertRaises(ValueError):
            reserve(-1, order)
        with self.assertRaises(ValueError):
            reserve(1, (0,) * SIZE)

    def test_inquiry_budget_and_abstention(self):
        for policy in POLICIES:
            for grant in range(BUDGET + 1):
                calls = []
                def local():
                    calls.append("local")
                    return Evidence(1, 0, len(calls), 1)
                def peer():
                    calls.append("peer")
                    return Evidence(0, 1, 0, 1)
                row = inquiry((0, 1, 2), 1, policy, grant, None, local, peer)
                self.assertEqual(tuple(calls), row["actions"])
                self.assertEqual(len(calls), row["cost"])
                self.assertLessEqual(row["cost"], grant)
                if grant < 2:
                    self.assertIsNone(row["decision"])
                else:
                    self.assertEqual(row["decision"], 1)
        old = Evidence(0, 0, 0, 2)
        row = inquiry((0, 1, 2), 3, "active_local", 1, old,
                      lambda: Evidence(3, 0, 0, 1), lambda: None)
        self.assertIsNone(row["decision"])
        self.assertNotIn(old, row["packets"])

    def test_replay_conservation_lineage_and_causality(self):
        for regime in REGIMES:
            world = fixture(201, regime)
            adj = graph("tiles", 201)
            for supply in SUPPLY:
                for lineage in LINEAGES:
                    for policy in POLICIES:
                        trace = simulate(world, adj, 201, policy, lineage, supply)
                        self.assertEqual(trace, simulate(world, adj, 201, policy, lineage, supply))
                        self.assertEqual(len(trace["events"]), SIZE * ROUNDS)
                        previous = INITIAL
                        memory = (None,) * SIZE
                        for tick, ledger in enumerate(trace["ledger"]):
                            if tick in BOUNDARIES and lineage == "reset":
                                memory = (None,) * SIZE
                            actual, samples, _, outage = world[tick]
                            batch = trace["events"][tick * SIZE:(tick + 1) * SIZE]
                            self.assertEqual(ledger["before"], previous)
                            self.assertEqual(ledger["added"], min(SUPPLY[supply], CAPACITY - previous))
                            self.assertEqual(ledger["available"], previous + ledger["added"])
                            self.assertEqual(ledger["reserved"], sum(ledger["grants"]))
                            self.assertLessEqual(ledger["reserved"], ledger["available"])
                            self.assertEqual(ledger["spent"], sum(e["cost"] for e in batch))
                            self.assertEqual(ledger["released"], ledger["reserved"] - ledger["spent"])
                            self.assertEqual(ledger["after"], ledger["available"] - ledger["spent"])
                            self.assertTrue(0 <= ledger["after"] <= CAPACITY)
                            previous = ledger["after"]
                            for i, e in enumerate(batch):
                                self.assertEqual(e["own"], memory[i])
                                self.assertEqual(e["generation"], tick // 12)
                                self.assertEqual(e["actual"], actual[i])
                                self.assertEqual(e["grant"], ledger["grants"][i])
                                self.assertEqual(e["cost"], len(e["actions"]))
                                self.assertLessEqual(e["cost"], e["grant"])
                                allowed = []
                                if memory[i] is not None:
                                    allowed.append(memory[i])
                                sample_iter = iter(samples[i])
                                for action in e["actions"]:
                                    if action == "local":
                                        allowed.append(next(sample_iter))
                                    else:
                                        self.assertEqual(policy, "active_peer")
                                        j = e["neighbor"]
                                        if j is not None and i not in outage and j not in outage:
                                            allowed.append(memory[j])
                                self.assertTrue(all(p in allowed for p in e["packets"]))
                                self.assertTrue(e["selected"] in allowed or e["selected"] is None)
                                if not e["grant"]:
                                    self.assertIsNone(e["decision"])
                                    self.assertFalse(e["packets"])
                                self.assertEqual(e["correct"], int(e["decision"] == actual[i]))
                                self.assertEqual(e["wrong"], int(e["decision"] is not None and e["decision"] != actual[i]))
                                self.assertEqual(e["net"], 3 * e["correct"] - 3 * e["wrong"] - e["cost"])
                            memory = tuple(e["selected"] for e in batch)
                        self.assertEqual(trace["final"], memory)
                        self.assertEqual(INITIAL + sum(r["added"] for r in trace["ledger"]),
                                         previous + sum(r["spent"] for r in trace["ledger"]))
                        row = metrics(trace)
                        self.assertAlmostEqual(row["coverage"], row["correct_rate"] + row["wrong_rate"])
                        if lineage == "reset":
                            self.assertEqual(row["boundary_memory"], 0)

    def test_report_bounds(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(result["seed_range"], [201, 201])
        self.assertEqual(len(result["rows"]), len(REGIMES) * len(SUPPLY) * len(LINEAGES) * len(POLICIES))
        self.assertEqual(len(result["paired"]), len(REGIMES))
        for row in result["paired"]:
            self.assertEqual(len(row["metrics"]), len(SUPPLY) * len(LINEAGES) * len(POLICIES))
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            report(31)
