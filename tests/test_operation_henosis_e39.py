"""Acceptance tests for the Henosis spatial benchmark."""
import unittest

from experiments.operation_henosis_e39 import (
    SIZE, ROUNDS, BUDGET, TOPOLOGIES, POLICIES, REGIMES,
    tiling, tile_edges, graph, connected, fixture, peer_slots, simulate, metrics, report,
)


class HenosisTests(unittest.TestCase):
    def test_tiling_and_contact_graph(self):
        tiles = tiling()
        self.assertEqual(len(tiles), SIZE)
        cells = [c for tile in tiles for c in tile]
        self.assertEqual(len(cells), len(set(cells)))
        self.assertEqual(set(cells), {(x, y) for x in range(12) for y in range(6)})
        for tile in tiles:
            self.assertEqual(len(tile), 4)
            degrees = sorted(sum(abs(x-a) + abs(y-b) == 1 for a,b in tile)
                             for x,y in tile)
            self.assertEqual(degrees, [1,1,2,2])
            self.assertEqual(sorted((max(x for x,y in tile)-min(x for x,y in tile),
                                     max(y for x,y in tile)-min(y for x,y in tile))), [1,2])
        expected = {(i,j) for i in range(SIZE) for j in range(i+1,SIZE)
                    if any(abs(x-a)+abs(y-b)==1 for x,y in tiles[i] for a,b in tiles[j])}
        self.assertEqual(tile_edges(), expected)
        self.assertTrue(connected(expected))

    def test_graph_controls(self):
        tiles = graph("tiles", 7)
        for seed in (1, 7, 19):
            for topology in TOPOLOGIES:
                adj = graph(topology, seed)
                self.assertEqual(adj, graph(topology, seed))
                for i, neighbors in enumerate(adj):
                    self.assertNotIn(i, neighbors)
                    self.assertEqual(len(neighbors), len(set(neighbors)))
                    self.assertTrue(all(i in adj[j] for j in neighbors))
                self.assertTrue(connected({(i,j) for i in range(SIZE) for j in adj[i] if i<j}))
                if topology == "rewired":
                    self.assertEqual(tuple(map(len, adj)), tuple(map(len, tiles)))
            self.assertNotEqual(graph("rewired", seed), tiles)
        self.assertEqual(peer_slots((3,), 1), (3,None))
        self.assertEqual(peer_slots((), 0), (None,None))
        self.assertEqual(peer_slots((1,2,3), 2), (3,1))

    def test_matched_replay_and_budget(self):
        for regime in REGIMES:
            world = fixture(7, regime)
            self.assertEqual(world, fixture(7, regime))
            baseline = None
            for topology in TOPOLOGIES:
                adj = graph(topology, 7)
                for policy in POLICIES:
                    trace = simulate(world, adj, policy)
                    self.assertEqual(trace, simulate(world, adj, policy))
                    self.assertEqual(len(trace["events"]), SIZE*ROUNDS)
                    memory = (None,)*SIZE
                    for tick, (truth, samples, orders, outage) in enumerate(world):
                        batch = trace["events"][tick*SIZE:(tick+1)*SIZE]
                        for i, e in enumerate(batch):
                            self.assertEqual(e["slots"], peer_slots(adj[i], tick))
                            self.assertEqual(e["actual"], truth[i])
                            self.assertEqual(e["unavailable"], outage)
                            self.assertTrue(1 <= e["cost"] <= BUDGET)
                            self.assertEqual(e["cost"], len(e["actions"]))
                            if policy != "active_selective":
                                self.assertEqual(e["cost"], BUDGET)
                            local = iter(samples[i])
                            allowed = []
                            if policy != "local" and memory[i] is not None:
                                allowed.append(memory[i])
                            for action in e["actions"]:
                                if action == "local":
                                    allowed.append(next(local))
                                else:
                                    j = e["slots"][int(action[-1])]
                                    if j is not None and i not in outage and j not in outage and memory[j] is not None:
                                        allowed.append(memory[j])
                            self.assertCountEqual(e["packets"], allowed)
                            self.assertIn(e["selected"], e["packets"])
                            self.assertEqual(e["correct"], int(e["decision"] == truth[i]))
                            self.assertEqual(e["wrong"], int(e["decision"] is not None and e["decision"] != truth[i]))
                            self.assertEqual(e["net"], 3*e["correct"]-3*e["wrong"]-e["cost"])
                        memory = tuple(e["selected"] for e in batch)
                    self.assertEqual(trace["final"], memory)
                    row = metrics(trace)
                    self.assertAlmostEqual(row["coverage"], row["correct_rate"]+row["wrong_rate"])
                    if policy == "local":
                        if baseline is None:
                            baseline = row
                        self.assertEqual(row, baseline)

    def test_outage_and_report(self):
        world = fixture(9, "outage")
        self.assertFalse(world[11][3])
        self.assertEqual(len(world[12][3]), 6)
        self.assertFalse(world[24][3])
        result = report(1)
        self.assertEqual(result["authority"], "NONE")
        self.assertEqual(len(result["rows"]), 80)
        self.assertEqual(len(result["paired"]), 5)
        with self.assertRaises(ValueError):
            report(0)
        with self.assertRaises(ValueError):
            graph("invalid", 1)
        with self.assertRaises(ValueError):
            fixture(1, "invalid")
