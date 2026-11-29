"""E3.6: evidence identity, self-memory and multi-peer exchange.

Finite synthetic benchmark. Origin IDs are simulator-issued, not authenticated.
No external authority, network access, or cosmological/consciousness claim.
"""
import argparse
import json
import random
from statistics import mean
from typing import NamedTuple

SIZE, ROUNDS, BUDGET = 9, 36, 3
CHANNELS = (0, 1, 2)
POLICIES = ("local", "self_memory", "peer_raw", "peer_unique")
REGIMES = ("stable", "drift", "heterogeneous", "correlated")


class Evidence(NamedTuple):
    tick: int
    origin: int
    sample: int
    value: int

    @property
    def identity(self):
        return (self.tick, self.origin, self.sample)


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
        common_error = rng.randrange(4) == 0
        samples, orders = [], []
        for i in range(SIZE):
            values = []
            for j in range(BUDGET):
                error = rng.randrange(4) == 0
                alternate = rng.randrange(2)
                if regime == "correlated" and common_error:
                    value = (actual[i] + 1) % 3
                else:
                    value = tuple(c for c in CHANNELS if c != actual[i])[alternate] if error else actual[i]
                values.append(Evidence(tick, i, j, value))
            samples.append(tuple(values))
            order = list(CHANNELS)
            rng.shuffle(order)
            orders.append(tuple(order))
        rounds.append((actual, tuple(samples), tuple(orders)))
    return tuple(rounds)


def select(packets, order, unique):
    """Vote over copies or distinct origins; fail closed on conflicting IDs."""
    by_id = {}
    conflicts = set()
    for packet in packets:
        key = packet.identity
        if key in by_id and by_id[key] != packet:
            conflicts.add(key)
        by_id[key] = packet
    accepted = tuple(p for p in packets if p.identity not in conflicts)
    if unique:
        accepted = tuple(dict.fromkeys(accepted))
    if not accepted:
        raise ValueError("no consistent evidence")
    votes = tuple(sum(p.value == c for p in accepted) for c in order)
    claim = order[votes.index(max(votes))]
    # Relay an original packet, not a newly minted vote or confidence score.
    chosen = max((p for p in accepted if p.value == claim),
                 key=lambda p: (p.tick, -p.origin, -p.sample))
    return claim, chosen, accepted, tuple(sorted(conflicts))


def simulate(world, policy):
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    memory = (None,) * SIZE
    events = []
    for tick, (actual, samples, orders) in enumerate(world):
        snapshot = memory
        next_memory = []
        for i in range(SIZE):
            peers = ((i - 1) % SIZE, (i + 1) % SIZE) if policy.startswith("peer") else ()
            # Peer policies acquire one observation and two messages; a
            # missing peer packet still costs the retrieval attempt.
            local = samples[i][:BUDGET - len(peers)]
            received = tuple(snapshot[p] for p in peers if snapshot[p] is not None)
            own = (snapshot[i],) if policy != "local" and snapshot[i] is not None else ()
            packets = own + received + local
            claim, selected, accepted, conflicts = select(packets, orders[i], policy == "peer_unique")
            cost = len(local) + len(peers)
            distinct = len({p.identity for p in packets})
            correct = int(claim == actual[i])
            events.append({
                "tick": tick, "agent": i, "peers": peers,
                "own": own, "received": received, "local": local,
                "packets": packets, "accepted": accepted, "conflicts": conflicts,
                "order": orders[i], "claim": claim, "selected": selected,
                "actual": actual[i], "correct": correct, "cost": cost,
                "duplicate_copies": len(packets) - distinct,
                "distinct": distinct, "net": 3 * correct - cost,
            })
            next_memory.append(selected)
        memory = tuple(next_memory)
    return {"policy": policy, "events": events, "final": memory}


def metrics(trace):
    events = trace["events"]
    return {
        "accuracy": mean(e["correct"] for e in events),
        "mean_cost": mean(e["cost"] for e in events),
        "mean_net": mean(e["net"] for e in events),
        "duplicate_copies": sum(e["duplicate_copies"] for e in events),
        "mean_distinct": mean(e["distinct"] for e in events),
        "mean_accepted": mean(len(e["accepted"]) for e in events),
        "mean_selected_age": mean(e["tick"] - e["selected"].tick for e in events),
        "wrong_unanimity_rounds": sum(
            len({e["claim"] for e in events[t * SIZE:(t + 1) * SIZE]}) == 1
            and not any(e["correct"] for e in events[t * SIZE:(t + 1) * SIZE])
            for t in range(ROUNDS)),
        "accuracy_by_epoch": [mean(e["correct"] for e in events if e["tick"] // 12 == epoch)
                              for epoch in range(3)],
    }


def report(seeds=9):
    if not isinstance(seeds, int) or not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    rows, paired = [], []
    for regime in REGIMES:
        records = {p: [] for p in POLICIES}
        for seed in range(1, seeds + 1):
            world = fixture(seed, regime)
            outcomes = {p: metrics(simulate(world, p)) for p in POLICIES}
            paired.append({"seed": seed, "regime": regime, "metrics": outcomes})
            for p, result in outcomes.items():
                records[p].append(result)
        for p, values in records.items():
            row = {"regime": regime, "policy": p}
            for key in values[0]:
                row[key] = ([mean(v[key][i] for v in values) for i in range(3)]
                            if key == "accuracy_by_epoch" else mean(v[key] for v in values))
            rows.append(row)
    return {"schema": "operation-logos-e36-v1", "status": "SIMULATED",
            "authority": "NONE", "agents": SIZE, "rounds": ROUNDS,
            "budget": BUDGET, "seeds": seeds, "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
