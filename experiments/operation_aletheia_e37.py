"""E3.7: freshness and shared-acquisition-time evidence weighting.

Synthetic comparison; shared acquisition tick is a correlation proxy, not proof
of statistical dependence. No external authority or consciousness claim.
"""
import argparse
import json
from collections import Counter
from fractions import Fraction
from statistics import mean

if __package__:
    from .operation_logos_e36 import (
        BUDGET, SIZE, ROUNDS, CHANNELS, REGIMES, fixture, select,
    )
else:
    from operation_logos_e36 import (
        BUDGET, SIZE, ROUNDS, CHANNELS, REGIMES, fixture, select,
    )

POLICIES = ("local", "self_memory", "peer_unique", "peer_fresh", "peer_grouped")


def resolve(packets, order, tick, policy):
    """Reject conflicts, deduplicate, then weight admissible evidence."""
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    if any(p.tick > tick or p.tick < 0 or p.value not in CHANNELS for p in packets):
        raise ValueError("invalid evidence")
    _, _, accepted, conflicts = select(packets, order, True)
    fresh = policy in ("peer_fresh", "peer_grouped")
    eligible = tuple(p for p in accepted if not fresh or tick - p.tick < 4)
    if not eligible:
        raise ValueError("no current evidence")
    counts = Counter(p.tick for p in eligible)
    scores = {c: Fraction(0) for c in CHANNELS}
    for p in eligible:
        weight = Fraction(4 - (tick - p.tick) if fresh else 1)
        if policy == "peer_grouped":
            weight /= counts[p.tick]
        scores[p.value] += weight
    claim = max(order, key=lambda c: scores[c])
    chosen = max((p for p in eligible if p.value == claim),
                 key=lambda p: (p.tick, -p.origin, -p.sample))
    return claim, chosen, eligible, conflicts, tuple(str(scores[c]) for c in CHANNELS)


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
            local = samples[i][:BUDGET - len(peers)]
            received = tuple(snapshot[p] for p in peers if snapshot[p] is not None)
            own = (snapshot[i],) if policy != "local" and snapshot[i] is not None else ()
            packets = own + received + local
            claim, chosen, eligible, conflicts, scores = resolve(
                packets, orders[i], tick, policy)
            correct = int(claim == actual[i])
            events.append({
                "tick": tick, "agent": i, "peers": peers, "own": own,
                "received": received, "local": local, "packets": packets,
                "eligible": eligible, "conflicts": conflicts, "scores": scores,
                "claim": claim, "selected": chosen, "actual": actual[i],
                "correct": correct, "cost": len(local) + len(peers),
                "expired": len({p.identity for p in packets if tick - p.tick >= 4})
                           if policy in ("peer_fresh", "peer_grouped") else 0,
                "disagreement": len({p.value for p in eligible}) > 1,
            })
            next_memory.append(chosen)
        memory = tuple(next_memory)
    return {"policy": policy, "events": events, "final": memory}


def metrics(trace):
    events = trace["events"]
    return {
        "accuracy": mean(e["correct"] for e in events),
        "mean_cost": mean(e["cost"] for e in events),
        "expired": sum(e["expired"] for e in events),
        "disagreement_rate": mean(e["disagreement"] for e in events),
        "mean_selected_age": mean(e["tick"] - e["selected"].tick for e in events),
        "accuracy_by_epoch": [mean(e["correct"] for e in events if e["tick"] // 12 == k)
                              for k in range(3)],
        "post_boundary_accuracy": mean(e["correct"] for e in events
                                       if e["tick"] in (12, 13, 14, 24, 25, 26)),
        "wrong_unanimity_rounds": sum(
            len({e["claim"] for e in events[t * SIZE:(t + 1) * SIZE]}) == 1
            and not any(e["correct"] for e in events[t * SIZE:(t + 1) * SIZE])
            for t in range(ROUNDS)),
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
    return {"schema": "operation-aletheia-e37-v1", "status": "SIMULATED",
            "authority": "NONE", "agents": SIZE, "rounds": ROUNDS,
            "budget": BUDGET, "seeds": seeds, "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
