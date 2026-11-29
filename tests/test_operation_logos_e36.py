"""Acceptance checks for evidence lineage and peer replication."""
import unittest

from experiments.operation_logos_e36 import (
    BUDGET, SIZE, ROUNDS, POLICIES, REGIMES,
    Evidence, fixture, metrics, report, select, simulate,
)


class LogosTests(unittest.TestCase):
    def test_copy_amplification(self):
        wrong = Evidence(0, 0, 0, 0)
        right_a = Evidence(1, 1, 0, 1)
        right_b = Evidence(1, 2, 0, 1)
        packets = (wrong, wrong, wrong, right_a, right_b)
        raw = select(packets, (0, 1, 2), False)
        unique = select(packets, (0, 1, 2), True)
        self.assertEqual(raw[0], 0)
        self.assertEqual(unique[0], 1)
        self.assertEqual(len(raw[2]), 5)
        self.assertEqual(len(unique[2]), 3)
        self.assertIn(unique[1], (right_a, right_b))

    def test_conflict_and_correlated_evidence(self):
        a = Evidence(0, 0, 0, 0)
        forged = Evidence(0, 0, 0, 2)
        b = Evidence(0, 1, 0, 1)
        for unique in (False, True):
            claim, chosen, accepted, conflicts = select(
                (a, forged, b), (0, 1, 2), unique)
            self.assertEqual((claim, chosen, accepted), (1, b, (b,)))
            self.assertEqual(conflicts, (a.identity,))
            with self.assertRaises(ValueError):
                select((a, forged), (0, 1, 2), unique)
        # Distinct IDs do not imply statistically independent errors.
        correlated = (a, Evidence(0, 1, 0, 0), Evidence(0, 2, 0, 0))
        self.assertEqual(select(correlated + (Evidence(0, 3, 0, 1),),
                                (0, 1, 2), True)[0], 0)

    def test_matched_replay_and_evidence_ledger(self):
        for regime in REGIMES:
            world = fixture(7, regime)
            self.assertEqual(world, fixture(7, regime))
            for policy in POLICIES:
                trace = simulate(world, policy)
                self.assertEqual(trace, simulate(world, policy))
                self.assertEqual(len(trace["events"]), SIZE * ROUNDS)
                memory = (None,) * SIZE
                for tick in range(ROUNDS):
                    batch = trace["events"][tick * SIZE:(tick + 1) * SIZE]
                    actual, samples, orders = world[tick]
                    for i, e in enumerate(batch):
                        peers = ((i - 1) % SIZE, (i + 1) % SIZE) if policy.startswith("peer") else ()
                        own = (memory[i],) if policy != "local" and memory[i] is not None else ()
                        received = tuple(memory[p] for p in peers if memory[p] is not None)
                        local = samples[i][:BUDGET - len(peers)]
                        self.assertEqual((e["tick"], e["agent"]), (tick, i))
                        self.assertEqual(e["peers"], peers)
                        self.assertEqual(e["own"], own)
                        self.assertEqual(e["received"], received)
                        self.assertEqual(e["local"], local)
                        self.assertEqual(e["packets"], own + received + local)
                        expected = select(e["packets"], orders[i], policy == "peer_unique")
                        self.assertEqual((e["claim"], e["selected"], e["accepted"], e["conflicts"]),
                                         expected)
                        self.assertIn(e["selected"], e["packets"])
                        self.assertEqual(e["cost"], len(local) + len(peers))
                        self.assertEqual(e["cost"], BUDGET)
                        self.assertEqual(e["distinct"], len({p.identity for p in e["packets"]}))
                        self.assertEqual(e["duplicate_copies"], len(e["packets"]) - e["distinct"])
                        self.assertEqual(e["actual"], actual[i])
                        self.assertEqual(e["correct"], int(e["claim"] == actual[i]))
                        self.assertEqual(e["net"], 3 * e["correct"] - e["cost"])
                        if policy == "peer_unique":
                            self.assertEqual(len(e["accepted"]), len({p.identity for p in e["accepted"]}))
                        self.assertLessEqual(e["selected"].tick, tick)
                    memory = tuple(e["selected"] for e in batch)
                self.assertEqual(trace["final"], memory)
            self.assertEqual(world, fixture(7, regime))

    def test_noisy_and_heterogeneous_controls(self):
        world = fixture(9, "heterogeneous")
        self.assertEqual(len(set(world[0][0])), 3)
        for tick, (_, samples, _) in enumerate(world):
            for i, packets in enumerate(samples):
                self.assertEqual([p.identity for p in packets],
                                 [(tick, i, j) for j in range(BUDGET)])
        world = fixture(9, "drift")
        self.assertNotEqual(world[11][0], world[12][0])
        self.assertNotEqual(world[23][0], world[24][0])
        for policy in POLICIES:
            self.assertEqual(metrics(simulate(world, policy))["mean_cost"], BUDGET)

    def test_report_limits(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(len(result["rows"]), 16)
        self.assertEqual(len(result["paired"]), 4)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            fixture(1, "invalid")
        with self.assertRaises(ValueError):
            simulate(fixture(1, "stable"), "invalid")
