"""E3.8 Nous: bounded inquiry and selective decisions.

Runs independently of E3.7 using the merged E3.6 synthetic fixtures.
No claim of calibrated confidence, consciousness, or external authority.
"""
import argparse
import json
from statistics import mean

if __package__:
    from .operation_logos_e36 import BUDGET, SIZE, ROUNDS, REGIMES, fixture, select
else:
    from operation_logos_e36 import BUDGET, SIZE, ROUNDS, REGIMES, fixture, select

POLICIES = ("local", "local_selective", "peer_fixed", "active_forced", "active_selective")


def evaluate(packets, order, tick):
    """Distinct evidence, one-round age limit, no duplicate confidence."""
    if any(p.tick > tick or p.tick < 0 or p.value not in order for p in packets):
        raise ValueError("invalid evidence")
    _, _, unique, conflicts = select(packets, order, True)
    current = tuple(p for p in unique if tick - p.tick <= 1)
    if not current:
        raise ValueError("no current evidence")
    scores = tuple(sum(p.value == value for p in current) for value in order)
    ranking = sorted(range(len(order)), key=lambda j: -scores[j])
    top, runner = ranking[:2]
    claim = order[top]
    chosen = max((p for p in current if p.value == claim),
                 key=lambda p: (p.tick, -p.origin, -p.sample))
    # A heuristic, not a probability: distinct observations may share errors.
    supported = scores[top] >= 2 and scores[top] > scores[runner]
    return claim, chosen, current, conflicts, scores, supported


def inquire(order, tick, policy, own, get_local, get_peer):
    """Callbacks enforce acquisition boundaries; only acquired data is inspected."""
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    packets, actions = [], []
    if policy.startswith("active") and own is not None:
        packets.append(own)
    def acquire(kind):
        if len(actions) >= BUDGET:
            raise ValueError("budget exceeded")
        if kind == "local":
            packet = get_local()
        else:
            packet = get_peer(int(kind[-1]))
        actions.append(kind)
        if packet is not None:
            packets.append(packet)
    acquire("local")
    if policy.startswith("local"):
        acquire("local")
        acquire("local")
    elif policy == "peer_fixed":
        if own is not None:
            packets.append(own)
        acquire("peer0")
        acquire("peer1")
    else:
        while len(actions) < BUDGET:
            state = evaluate(packets, order, tick)
            if state[-1]:
                break
            # If there is only one current observation, try a different
            # source once. On disagreement, acquire local evidence instead.
            kind = "peer0" if len(state[2]) == 1 and "peer0" not in actions else "local"
            acquire(kind)
    claim, chosen, current, conflicts, scores, supported = evaluate(packets, order, tick)
    decision = None if policy.endswith("selective") and not supported else claim
    return {"actions": tuple(actions), "packets": tuple(packets),
            "eligible": current, "conflicts": conflicts, "scores": scores,
            "supported": supported, "claim": claim, "selected": chosen,
            "decision": decision, "cost": len(actions)}


def simulate(world, policy):
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    memory = (None,) * SIZE
    events = []
    for tick, (actuals, samples, orders) in enumerate(world):
        snapshot = memory
        following = []
        for i in range(SIZE):
            peers = ((i - 1) % SIZE, (i + 1) % SIZE)
            local = iter(samples[i])
            row = inquire(orders[i], tick, policy, snapshot[i],
                          lambda: next(local), lambda n: snapshot[peers[n]])
            decision = row["decision"]
            correct = int(decision == actuals[i])
            wrong = int(decision is not None and not correct)
            row.update({"tick": tick, "agent": i, "actual": actuals[i],
                        "correct": correct, "wrong": wrong,
                        "net": 3 * correct - 3 * wrong - row["cost"]})
            events.append(row)
            # Even when abstaining, retain a raw observation, not an asserted
            # conclusion. This keeps forced/selective evidence paths matched.
            following.append(row["selected"])
        memory = tuple(following)
    return {"policy": policy, "events": events, "final": memory}


def metrics(trace):
    events = trace["events"]
    decided = sum(e["decision"] is not None for e in events)
    correct = sum(e["correct"] for e in events)
    return {
        "coverage": decided / len(events),
        "correct_rate": correct / len(events),
        "selective_accuracy": correct / decided if decided else None,
        "wrong_rate": mean(e["wrong"] for e in events),
        "mean_cost": mean(e["cost"] for e in events),
        "mean_net": mean(e["net"] for e in events),
        "peer_attempts": sum(a.startswith("peer") for e in events for a in e["actions"]),
        "unsupported_rate": mean(not e["supported"] for e in events),
        "post_boundary_correct_rate": mean(e["correct"] for e in events
                                           if e["tick"] in (12, 13, 14, 24, 25, 26)),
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
                available = [v[key] for v in values if v[key] is not None]
                row[key] = mean(available) if available else None
            rows.append(row)
    return {"schema": "operation-nous-e38-v1", "status": "SIMULATED",
            "authority": "NONE", "agents": SIZE, "rounds": ROUNDS,
            "max_budget": BUDGET, "seeds": seeds, "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
