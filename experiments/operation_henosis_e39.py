"""E3.9: spatial topology and bounded collective discovery.

Finite L-tetromino block tiling inspired by a visual reference; not a claim
of aperiodicity, physical cosmology, or autonomous authority.
"""
import argparse
import json
import random
from statistics import mean

if __package__:
    from .operation_logos_e36 import Evidence
    from .operation_aletheia_e37 import resolve
    from .operation_nous_e38 import inquire
else:
    from operation_logos_e36 import Evidence
    from operation_aletheia_e37 import resolve
    from operation_nous_e38 import inquire

SIZE, ROUNDS, BUDGET = 18, 36, 3
TOPOLOGIES = ("ring", "lattice", "tiles", "rewired")
POLICIES = ("local", "fresh", "grouped", "active_selective")
REGIMES = ("stable", "drift", "heterogeneous", "correlated", "outage")


def tiling():
    """Nine 2x4 blocks; each contains two L tetrominoes.
    Alternate reflection and rotate the entire block 180 degrees as needed.
    """
    tiles = []
    base = ({(0, 0), (1, 0), (2, 0), (0, 1)},
            {(3, 0), (1, 1), (2, 1), (3, 1)})
    for row in range(3):
        for col in range(3):
            for tile in base:
                points = set()
                for x, y in tile:
                    if (row + col) % 2:
                        x = 3 - x
                    if row % 2:
                        x, y = 3 - x, 1 - y
                    points.add((4 * col + x, 2 * row + y))
                tiles.append(tuple(sorted(points)))
    return tuple(tiles)


def tile_edges():
    owner = {cell: i for i, tile in enumerate(tiling()) for cell in tile}
    edges = set()
    for (x, y), i in owner.items():
        for cell in ((x + 1, y), (x, y + 1)):
            j = owner.get(cell, i)
            if i != j:
                edges.add(tuple(sorted((i, j))))
    return edges


def adjacency(edges):
    return tuple(tuple(sorted(b if a == i else a for a, b in edges if i in (a, b)))
                 for i in range(SIZE))


def connected(edges):
    adj = adjacency(edges)
    seen, todo = {0}, [0]
    while todo:
        for j in adj[todo.pop()]:
            if j not in seen:
                seen.add(j)
                todo.append(j)
    return len(seen) == SIZE


def graph(topology, seed):
    if topology == "ring":
        edges = {tuple(sorted((i, (i + 1) % SIZE))) for i in range(SIZE)}
    elif topology == "lattice":
        edges = {(i, j) for i in range(SIZE) for j in (i + 1, i + 6)
                 if j < SIZE and (j != i + 1 or i % 6 != 5)}
    elif topology in ("tiles", "rewired"):
        edges = tile_edges()
        if topology == "rewired":
            rng = random.Random(seed)
            for _ in range(180):
                first, second = rng.sample(sorted(edges), 2)
                a, b = first
                c, d = second
                if len({a, b, c, d}) != 4:
                    continue
                if rng.randrange(2):
                    c, d = d, c
                new = {tuple(sorted((a, c))), tuple(sorted((b, d)))}
                if new & edges:
                    continue
                proposal = edges - {first, second} | new
                if connected(proposal):
                    edges = proposal
    else:
        raise ValueError("invalid topology")
    return adjacency(edges)


def fixture(seed, regime):
    if regime not in REGIMES:
        raise ValueError("invalid regime")
    rng = random.Random(seed)
    truth = rng.randrange(3)
    rounds = []
    for tick in range(ROUNDS):
        if regime == "drift" and tick in (12, 24):
            truth = (truth + 1) % 3
        actual = tuple((truth + i % 3) % 3 if regime == "heterogeneous" else truth
                       for i in range(SIZE))
        burst = rng.randrange(4) == 0
        samples, orders = [], []
        for i in range(SIZE):
            row = []
            for j in range(BUDGET):
                error, alt = rng.randrange(4), rng.randrange(2)
                value = actual[i]
                if regime == "correlated" and burst:
                    value = (value + 1) % 3
                elif error == 0:
                    value = tuple(c for c in range(3) if c != value)[alt]
                row.append(Evidence(tick, i, j, value))
            samples.append(tuple(row))
            order = list(range(3))
            rng.shuffle(order)
            orders.append(tuple(order))
        unavailable = (0, 3, 6, 9, 12, 15) if regime == "outage" and 12 <= tick < 24 else ()
        rounds.append((actual, tuple(samples), tuple(orders), unavailable))
    return tuple(rounds)


def peer_slots(neighbors, tick):
    if not neighbors:
        return (None, None)
    return tuple(neighbors[(tick + k) % len(neighbors)] if k < len(neighbors)
                 else None for k in range(2))


def simulate(world, adj, policy):
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    memory = (None,) * SIZE
    events = []
    for tick, (actual, samples, orders, unavailable) in enumerate(world):
        snapshot = memory
        following = []
        for i in range(SIZE):
            slots = peer_slots(adj[i], tick)
            def receive(k):
                j = slots[k]
                return snapshot[j] if j is not None and j not in unavailable and i not in unavailable else None
            if policy in ("local", "active_selective"):
                observations = iter(samples[i])
                row = inquire(orders[i], tick, policy, snapshot[i],
                              lambda: next(observations), receive)
                chosen, decision = row["selected"], row["decision"]
                cost, actions, packets = row["cost"], row["actions"], row["packets"]
            else:
                received = tuple(p for k in range(2) if (p := receive(k)) is not None)
                own = (snapshot[i],) if snapshot[i] is not None else ()
                packets = own + received + samples[i][:1]
                decision, chosen, _, _, _ = resolve(
                    packets, orders[i], tick, "peer_fresh" if policy == "fresh" else "peer_grouped")
                actions, cost = ("local", "peer0", "peer1"), BUDGET
            correct = int(decision == actual[i])
            wrong = int(decision is not None and not correct)
            events.append({"tick": tick, "agent": i, "slots": slots, "unavailable": unavailable,
                           "actions": actions, "packets": packets, "selected": chosen,
                           "decision": decision, "actual": actual[i], "correct": correct,
                           "wrong": wrong, "cost": cost, "net": 3 * correct - 3 * wrong - cost})
            following.append(chosen)
        memory = tuple(following)
    return {"policy": policy, "events": events, "final": memory}


def metrics(trace):
    events = trace["events"]
    return {"coverage": mean(e["decision"] is not None for e in events),
            "correct_rate": mean(e["correct"] for e in events),
            "wrong_rate": mean(e["wrong"] for e in events),
            "mean_cost": mean(e["cost"] for e in events),
            "mean_net": mean(e["net"] for e in events),
            "middle_correct_rate": mean(e["correct"] for e in events if 12 <= e["tick"] < 24),
            "late_correct_rate": mean(e["correct"] for e in events if e["tick"] >= 24),
            "peer_attempts": sum(a.startswith("peer") for e in events for a in e["actions"])}


def report(seeds=9):
    if not isinstance(seeds, int) or not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    rows, paired = [], []
    for regime in REGIMES:
        for seed in range(1, seeds + 1):
            world = fixture(seed, regime)
            outcomes = {}
            for topology in TOPOLOGIES:
                adj = graph(topology, seed)
                outcomes[topology] = {"degrees": [len(n) for n in adj],
                                      "metrics": {p: metrics(simulate(world, adj, p)) for p in POLICIES}}
            paired.append({"seed": seed, "regime": regime, "outcomes": outcomes})
        subset = [r for r in paired if r["regime"] == regime]
        for topology in TOPOLOGIES:
            for policy in POLICIES:
                values = [r["outcomes"][topology]["metrics"][policy] for r in subset]
                rows.append({"regime": regime, "topology": topology, "policy": policy,
                             **{k: mean(v[k] for v in values) for k in values[0]}})
    return {"schema": "operation-henosis-e39-v1", "status": "SIMULATED",
            "authority": "NONE", "agents": SIZE, "rounds": ROUNDS,
            "max_budget": BUDGET, "seeds": seeds, "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
