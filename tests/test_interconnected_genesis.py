"""Acceptance checks for the E3.2 dependency visibility experiment."""
import unittest

from experiments.interconnected_genesis_e32 import (
    CAPACITY, GROUPS, MODES, REGIMES, ROUNDS, SIZE,
    fixture, metrics, report, simulate,
)


class InterconnectedGenesisTests(unittest.TestCase):
    def test_paired_fixtures_and_replay(self):
        for regime in REGIMES:
            world = fixture(7, regime)
            self.assertEqual(world, fixture(7, regime))
            self.assertNotEqual(world, fixture(8, regime))
            for mode in MODES:
                trace = simulate(world, regime, mode)
                self.assertEqual(trace, simulate(world, regime, mode))
                self.assertEqual(trace["initial"], world[0])
                self.assertEqual(len(trace["events"]), GROUPS * ROUNDS)
            self.assertEqual(world, fixture(7, regime))

    def test_conservation_and_allocation(self):
        for regime in REGIMES:
            for mode in MODES:
                trace = simulate(fixture(11, regime), regime, mode)
                ledger = list(trace["initial"])
                totals = [0] * (GROUPS * SIZE)
                for event in trace["events"]:
                    g = event["group"]
                    self.assertEqual(event["before"], ledger[g])
                    self.assertEqual(event["added"],
                                     min(REGIMES[regime], CAPACITY - ledger[g]))
                    self.assertEqual(event["after"],
                                     ledger[g] + event["added"] - sum(event["allocation"]))
                    self.assertTrue(0 <= event["after"] <= CAPACITY)
                    for i, (a, r) in enumerate(zip(event["allocation"], event["requests"])):
                        self.assertTrue(0 <= a <= r <= 3)
                        totals[g * SIZE + i] += a
                    ledger[g] = event["after"]
                self.assertEqual(tuple(ledger), trace["final"])
                self.assertEqual(tuple(totals), trace["totals"])
                self.assertEqual(sum(trace["initial"]) +
                                 metrics(trace)["accepted_regeneration"],
                                 sum(trace["final"]) + sum(totals))

    def test_information_isolation(self):
        world = fixture(3, "renewable")
        for mode in MODES:
            trace = simulate(world, "renewable", mode)
            known = [[mode == "inherited"] * SIZE for _ in range(GROUPS)]
            for event in trace["events"]:
                g, t = event["group"], event["tick"]
                demands, _ = world[1][t][g]
                self.assertEqual(event["visible"], tuple(known[g]))
                available = event["before"] + event["added"]
                for i in range(SIZE):
                    expected = 1 if known[g][i] and available < 27 else demands[i]
                    self.assertEqual(event["requests"][i], expected)
                    if mode == "discovered" and event["allocation"][i] < expected:
                        known[g][i] = True
                self.assertEqual(event["known_after"], tuple(known[g]))
            if mode == "blind":
                self.assertEqual(metrics(trace)["visible_observations"], 0)
            elif mode == "inherited":
                self.assertEqual(metrics(trace)["visible_observations"], GROUPS * SIZE * ROUNDS)
            else:
                self.assertGreater(metrics(trace)["visible_observations"], 0)

    def test_report_and_input_limits(self):
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(result["agents"], 369)
        self.assertEqual(len(result["rows"]), len(MODES) * len(REGIMES))
        self.assertEqual(len(result["paired"]), len(REGIMES))
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            report(91)
        with self.assertRaises(ValueError):
            fixture(1, "invalid")
        with self.assertRaises(ValueError):
            simulate(fixture(1, "scarce"), "scarce", "invalid")


if __name__ == "__main__":
    unittest.main()
