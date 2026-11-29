"""Relationship discovery controls and evidence-acquisition replay."""
import unittest

from experiments.operation_emergence_e50 import (
    SIZE, ROUNDS, BUDGET, REGIMES, POLICIES, WINDOW, SEED_START,
    priorities, choose, update, simulate, metrics, fixture, report,
)
from experiments.operation_logos_e36 import Evidence


class EmergenceTests(unittest.TestCase):
    def test_selection_and_bounded_history(self):
        order = tuple(range(1, SIZE))
        history = tuple(() for _ in range(SIZE))
        local = Evidence(1, 0, 0, 2)
        reply = Evidence(0, 5, 0, 2)
        for _ in range(WINDOW + 3):
            history = update(history, 5, reply, local)
        self.assertEqual(history[5], (1,) * WINDOW)
        self.assertEqual(choose("adaptive", 1, order, history, 1), (5, SIZE - 1))
        self.assertEqual(choose("adaptive", 1, order, history, 3), (1, 0))
        for _ in range(WINDOW):
            history = update(history, 5, None, local)
        self.assertEqual(history[5], (0,) * WINDOW)
        self.assertEqual(choose("adaptive", 1, order, history, 4)[0], 1)
        self.assertEqual(choose("fixed", 5, order, history, 4), (5, 0))
        self.assertEqual(choose("random", 5, order, history, 4), (1, 0))
        self.assertEqual(choose("local", 5, order, history, 4), (None, 0))

    def test_matched_replay_and_causality(self):
        for regime in REGIMES:
            world = fixture(SEED_START, regime)
            for policy in POLICIES:
                trace = simulate(world, SEED_START, policy)
                self.assertEqual(trace, simulate(world, SEED_START, policy))
                self.assertEqual(len(trace["events"]), SIZE * ROUNDS)
                histories = tuple(tuple(() for _ in range(SIZE)) for _ in range(SIZE))
                published = (None,) * SIZE
                for tick, (truth, samples, orders, outage) in enumerate(world):
                    batch = trace["events"][tick * SIZE:(tick + 1) * SIZE]
                    for i, e in enumerate(batch):
                        order = priorities(SEED_START, tick, i)
                        self.assertEqual(set(order), set(range(SIZE)) - {i})
                        self.assertEqual(e["history"], histories[i])
                        peer, scored = choose(policy, priorities(SEED_START, 0, i)[0],
                                              order, histories[i], tick)
                        self.assertEqual((e["peer"], e["candidate_scores"]), (peer, scored))
                        self.assertEqual(e["cost"], BUDGET)
                        self.assertEqual(e["local"], samples[i][:3 if peer is None else 2])
                        expected = published[peer] if peer is not None and peer not in outage and i not in outage else None
                        self.assertEqual(e["reply"], expected)
                        self.assertEqual(e["packets"], e["local"] + ((expected,) if expected is not None else ()))
                        self.assertIn(e["selected"], e["packets"])
                        self.assertEqual(e["correct"], int(e["decision"] == truth[i]))
                        self.assertEqual(e["wrong"], int(e["decision"] is not None and e["decision"] != truth[i]))
                        self.assertEqual(e["net"], 3*e["correct"]-3*e["wrong"]-BUDGET)
                        h = update(histories[i], peer, expected, e["local"][0]) if policy == "adaptive" else histories[i]
                        self.assertEqual(e["history_after"], h)
                        self.assertTrue(all(len(row) <= WINDOW for row in h))
                    histories = tuple(e["history_after"] for e in batch)
                    published = tuple(row[0] for row in samples)
                self.assertEqual(trace["history"], histories)
                row = metrics(trace)
                self.assertAlmostEqual(row["coverage"], row["correct_rate"] + row["wrong_rate"])
                self.assertEqual(row["acquisition_units"], SIZE*ROUNDS*BUDGET)
                if policy in ("local", "fixed"):
                    self.assertEqual(row["switches"], 0)

    def test_report_and_limits(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(result["seed_range"], [SEED_START, SEED_START])
        self.assertEqual(len(result["rows"]), len(REGIMES)*len(POLICIES))
        self.assertEqual(len(result["paired"]), len(REGIMES))
        for row in result["rows"]:
            if row["policy"] == "local":
                self.assertIsNone(row["context_match_rate"])
                self.assertIsNone(row["reply_correct_per_attempt"])
            else:
                self.assertEqual(row["peer_attempts"], SIZE*ROUNDS)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            report(31)
