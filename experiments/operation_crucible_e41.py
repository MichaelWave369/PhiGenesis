"""E4.1: held-out spatial robustness of the E3.9 chamber.

Uses previously unused seeds and matched placement/scheduling interventions.
Descriptive paired tests; no physical or consciousness claim.
"""
import argparse
import json
import random
from statistics import mean

if __package__:
    from .operation_henosis_e39 import (
        SIZE, ROUNDS, POLICIES, REGIMES, fixture, graph, simulate, metrics,
    )
else:
    from operation_henosis_e39 import (
        SIZE, ROUNDS, POLICIES, REGIMES, fixture, graph, simulate, metrics,
    )

PLACEMENTS = ("original", "permuted")
TOPOLOGIES = ("tiles", "rewired")
SEED_START = 101


def permutation(seed):
    labels = list(range(SIZE))
    random.Random(seed * 100003 + 71).shuffle(labels)
    return tuple(labels)


def place(world, mapping):
    """mapping[new position] = old participant; preserve complete local histories."""
    if sorted(mapping) != list(range(SIZE)):
        raise ValueError("invalid permutation")
    rounds = []
    for actual, samples, orders, outage in world:
        rounds.append((
            tuple(actual[old] for old in mapping),
            tuple(tuple(p._replace(origin=new) for p in samples[old])
                  for new, old in enumerate(mapping)),
            tuple(orders[old] for old in mapping),
            tuple(new for new, old in enumerate(mapping) if old in outage),
        ))
    return tuple(rounds)


def schedule(adj, seed):
    """Matched per-node random neighbor priorities, independent of observations."""
    rng = random.Random(seed * 100019 + 83)
    priorities = []
    for _ in range(SIZE):
        order = list(range(SIZE))
        rng.shuffle(order)
        priorities.append({j: k for k, j in enumerate(order)})
    return tuple(tuple(sorted(neighbors, key=priorities[i].__getitem__))
                 for i, neighbors in enumerate(adj))


def components(adj, removed=()):
    remaining = set(range(SIZE)) - set(removed)
    sizes = []
    while remaining:
        root = min(remaining)
        remaining.remove(root)
        todo = [root]
        count = 0
        while todo:
            i = todo.pop()
            count += 1
            for j in adj[i]:
                if j in remaining:
                    remaining.remove(j)
                    todo.append(j)
        sizes.append(count)
    return sorted(sizes, reverse=True)


def graph_metrics(adj, removed):
    distances = []
    for i in range(SIZE):
        dist, queue = {i: 0}, [i]
        for j in queue:
            for k in adj[j]:
                if k not in dist:
                    dist[k] = dist[j] + 1
                    queue.append(k)
        distances.extend(dist[j] for j in range(i+1, SIZE) if j in dist)
    sizes = components(adj, removed)
    return {"edges": sum(map(len, adj)) // 2,
            "degrees": list(map(len, adj)),
            "mean_path": mean(distances) if distances else None,
            "outage_components": sizes,
            "largest_outage_component": max(sizes, default=0)}


def paired_delta(rows, metric):
    deltas = [row["outcomes"]["tiles"][metric] -
              row["outcomes"]["rewired"][metric] for row in rows]
    return {"mean_delta": mean(deltas), "min_delta": min(deltas),
            "max_delta": max(deltas),
            "tile_wins": sum(x > 1e-12 for x in deltas),
            "ties": sum(abs(x) <= 1e-12 for x in deltas),
            "tile_losses": sum(x < -1e-12 for x in deltas)}


def report(seeds=9, rewires=3):
    if type(seeds) is not int or not 1 <= seeds <= 30:
        raise ValueError("seeds must be 1..30")
    if type(rewires) is not int or not 1 <= rewires <= 9:
        raise ValueError("rewires must be 1..9")
    paired, summaries = [], []
    for regime in REGIMES:
        for seed in range(SEED_START, SEED_START + seeds):
            base = fixture(seed, regime)
            for placement in PLACEMENTS:
                mapping = permutation(seed) if placement == "permuted" else tuple(range(SIZE))
                world = place(base, mapping)
                removed = world[12][3]
                tile = schedule(graph("tiles", seed), seed)
                tile_scores = {p: metrics(simulate(world, tile, p)) for p in POLICIES}
                for replicate in range(rewires):
                    rewired = schedule(graph("rewired", seed * 1009 + replicate), seed)
                    if tuple(map(len, tile)) != tuple(map(len, rewired)):
                        raise ValueError("degree mismatch")
                    rewired_scores = {p: metrics(simulate(world, rewired, p)) for p in POLICIES}
                    if tile_scores["local"] != rewired_scores["local"]:
                        raise ValueError("local baseline depends on topology")
                    for policy in POLICIES:
                        paired.append({"seed": seed, "regime": regime,
                                       "placement": placement, "rewire": replicate,
                                       "mapping": mapping, "policy": policy,
                                       "graphs": {"tiles": graph_metrics(tile, removed),
                                                  "rewired": graph_metrics(rewired, removed)},
                                       "outcomes": {"tiles": tile_scores[policy],
                                                    "rewired": rewired_scores[policy]}})
    for regime in REGIMES:
        for placement in PLACEMENTS:
            for policy in POLICIES:
                rows = [r for r in paired if (r["regime"], r["placement"], r["policy"]) ==
                        (regime, placement, policy)]
                # Average rewires within each seed before counting wins/losses.
                # The same tile run is not a new independent replicate per rewire.
                per_seed = []
                for seed in range(SEED_START, SEED_START + seeds):
                    group = [r for r in rows if r["seed"] == seed]
                    per_seed.append({"outcomes": {
                        topology: {key: mean(r["outcomes"][topology][key] for r in group)
                                   for key in group[0]["outcomes"][topology]}
                        for topology in TOPOLOGIES}})
                summaries.append({"regime": regime, "placement": placement,
                                  "policy": policy, "seeds": seeds, "rewires_per_seed": rewires,
                                  "contrasts": {key: paired_delta(per_seed, key)
                                                for key in ("correct_rate", "mean_net",
                                                            "coverage", "middle_correct_rate",
                                                            "late_correct_rate")}})
    return {"schema": "operation-crucible-e41-v1", "status": "SIMULATED",
            "authority": "NONE", "seed_range": [SEED_START, SEED_START + seeds - 1],
            "rewires_per_seed": rewires, "paired": paired, "summaries": summaries,
            "limitations": ["Seed-level descriptive contrasts, not significance tests.",
                            "Fixed periodic tiling, not a reconstructed or aperiodic tiling.",
                            "Rewiring is not a uniform graph sampler.",
                            "Placement permutations do not model all spatial context patterns.",
                            "Neighbor scheduling is randomized for both placement arms.",
                            "Higher coverage is not necessarily better; inspect error and net utility."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    parser.add_argument("--rewires", type=int, default=3)
    args = parser.parse_args()
    print(json.dumps(report(args.seeds, args.rewires), indent=2, allow_nan=False))
