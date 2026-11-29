"""Acceptance tests for the held-out spatial robustness chamber."""
import unittest

from experiments.operation_crucible_e41 import (
    SIZE, SEED_START, PLACEMENTS, REGIMES, POLICIES, permutation, place,
    schedule, components, graph_metrics, paired_delta, report, fixture, graph,
    simulate, metrics,
)


class CrucibleTests(unittest.TestCase):
    def test_permutation_preserves_local_history(self):
        mapping = permutation(101)
        self.assertEqual(mapping, permutation(101))
        self.assertEqual(sorted(mapping), list(range(SIZE)))
        self.assertNotEqual(mapping, tuple(range(SIZE)))
        for regime in REGIMES:
            world = fixture(101, regime)
            placed = place(world, mapping)
            inverse = tuple(mapping.index(i) for i in range(SIZE))
            self.assertEqual(place(placed, inverse), world)
            for original, changed in zip(world, placed):
                actual, samples, orders, outage = original
                a, s, o, u = changed
                for new, old in enumerate(mapping):
                    self.assertEqual(a[new], actual[old])
                    self.assertEqual(o[new], orders[old])
                    self.assertEqual(s[new], tuple(p._replace(origin=new) for p in samples[old]))
                    self.assertEqual(new in u, old in outage)
            adj = graph("tiles", 101)
            self.assertEqual(metrics(simulate(world, adj, "local")),
                             metrics(simulate(placed, adj, "local")))
        with self.assertRaises(ValueError):
            place(world, (0,) * SIZE)

    def test_graph_invariants(self):
        for seed in (101, 102, 109):
            tile = graph("tiles", seed)
            rewired = graph("rewired", seed * 1009)
            for adj in (tile, rewired):
                ordered = schedule(adj, seed)
                self.assertEqual(ordered, schedule(adj, seed))
                self.assertEqual(tuple(map(set, ordered)), tuple(map(set, adj)))
                self.assertEqual(components(ordered), [SIZE])
                removed = (0, 3, 6, 9, 12, 15)
                result = graph_metrics(ordered, removed)
                self.assertEqual(sum(result["outage_components"]), SIZE - len(removed))
                self.assertEqual(result["edges"], sum(map(len, adj)) // 2)
                self.assertGreaterEqual(result["mean_path"], 1)
                self.assertEqual(components(ordered, tuple(range(SIZE))), [])
            self.assertEqual(tuple(map(len, tile)), tuple(map(len, rewired)))

    def test_signed_contrasts(self):
        rows = [{"outcomes": {"tiles": {"x": a}, "rewired": {"x": b}}}
                for a, b in ((3, 1), (1, 2), (3, 3))]
        result = paired_delta(rows, "x")
        self.assertEqual((result["tile_wins"], result["ties"], result["tile_losses"]), (1, 1, 1))
        self.assertAlmostEqual(result["mean_delta"], 1 / 3)

    def test_report_pairing_and_bounds(self):
        result = report(1, 2)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(result["seed_range"], [SEED_START, SEED_START])
        self.assertEqual(len(result["paired"]), len(REGIMES) * len(PLACEMENTS) * len(POLICIES) * 2)
        self.assertEqual(len(result["summaries"]), len(REGIMES) * len(PLACEMENTS) * len(POLICIES))
        for row in result["paired"]:
            self.assertEqual(row["graphs"]["tiles"]["degrees"], row["graphs"]["rewired"]["degrees"])
            if row["policy"] == "local":
                self.assertEqual(row["outcomes"]["tiles"], row["outcomes"]["rewired"])
        for row in result["summaries"]:
            for contrast in row["contrasts"].values():
                self.assertEqual(contrast["tile_wins"] + contrast["ties"] + contrast["tile_losses"], 1)
        with self.assertRaises(ValueError):
            report(0, 2)
        with self.assertRaises(ValueError):
            report(1, 0)
