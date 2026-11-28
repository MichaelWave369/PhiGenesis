"""E3.4: bounded adaptive trust, with matched acquisition budgets.

The environment and parent records are simulated. An audit is a noiseless
binary probe, not cryptographic attestation or evidence of consciousness.
"""
import argparse
import json
import random
from statistics import mean

if __package__:
    from .operation_sophia_e33 import CHANNELS, DRIFT, DEPTH, fixture
else:
    from operation_sophia_e33 import CHANNELS, DRIFT, DEPTH, fixture

POLICIES = ("independent", "trust", "verify", "adaptive")
BUDGETS = (0, 1, 2, 3)
REWARD = 3


def order_for(seed, node):
    rng = random.Random(seed * 1000003 + node)
    order = list(CHANNELS)
    rng.shuffle(order)
    return tuple(order)


def plan(policy, budget, history, depth):
    """Return retrieval and verification choices without ground-truth access.

    All policies receive the same type of free, lineage-local audit metadata.
    Adaptive uses only the observed outcomes, never the hidden drift parameter.
    """
    if policy not in POLICIES or budget not in BUDGETS:
        raise ValueError("invalid treatment")
    hits, audits = history
    if policy == "independent" or budget == 0:
        return False, True
    if policy == "trust":
        return True, False
    if policy == "verify":
        return True, True
    # Explicit exploration at every third depth, or until two audited claims.
    # A Laplace-smoothed estimate is a heuristic, not calibrated confidence.
    explore = budget >= 2 and (audits < 2 or depth % 3 == 0)
    estimate = (hits + 1) / (audits + 2)
    if explore:
        return True, True
    if estimate >= 0.75:
        return True, False
    if estimate >= 0.5 and budget >= 2:
        return True, True
    return False, True


def decide(order, budget, retrieve, verify, get_prior, probe):
    """Pure bounded decision; retrieval and each binary probe cost one unit."""
    if budget not in BUDGETS or (retrieve and budget == 0):
        raise ValueError("invalid budget")
    candidates = list(order)
    prior = get_prior() if retrieve else None
    if retrieve:
        candidates.remove(prior)
        candidates.insert(0, prior)
        budget -= 1
    evidence = []
    if verify:
        while budget and len(candidates) > 1:
            candidate = candidates[0]
            hit = probe(candidate)
            evidence.append((candidate, hit))
            budget -= 1
            if hit:
                break
            candidates.pop(0)
    return candidates[0], prior, tuple(evidence)


def simulate(world, seed, policy, budget):
    if policy not in POLICIES or budget not in BUDGETS:
        raise ValueError("invalid treatment")
    claims = {0: world[0][2]}
    histories = {0: (0, 0)}
    events = []
    for node, (parent, depth, actual) in enumerate(world[1:], 1):
        history = histories[parent]
        retrieve, verify = plan(policy, budget, history, depth)
        order = order_for(seed, node)
        claim, prior, probes = decide(
            order, budget, retrieve, verify,
            lambda: claims[parent], lambda c: c == actual)
        # Only a directly tested parent claim updates ancestral audit evidence.
        hits, audits = history
        for candidate, hit in probes:
            if prior is not None and candidate == prior:
                hits += int(hit)
                audits += 1
        histories[node] = (hits, audits)
        claims[node] = claim
        cost = int(retrieve) + len(probes)
        correct = int(claim == actual)
        events.append({
            "node": node, "parent": parent, "depth": depth,
            "history": history, "history_after": histories[node],
            "order": order, "retrieve": retrieve, "verify": verify,
            "prior": prior, "probes": probes, "claim": claim,
            "actual": actual, "correct": correct,
            "cost": cost, "net": REWARD * correct - cost,
        })
    return {"policy": policy, "budget": budget, "seed": seed,
            "root_claim": claims[0], "events": events}


def metrics(trace):
    events = trace["events"]
    return {
        "accuracy": mean(e["correct"] for e in events),
        "mean_cost": mean(e["cost"] for e in events),
        "mean_net": mean(e["net"] for e in events),
        "retrieval_rate": mean(e["retrieve"] for e in events),
        "audit_count": sum(e["history_after"][1] - e["history"][1] for e in events),
        "revision_count": sum(e["prior"] is not None and e["claim"] != e["prior"]
                              for e in events),
        "accuracy_by_depth": [mean(e["correct"] for e in events if e["depth"] == d)
                              for d in range(1, DEPTH + 1)],
    }


def report(seeds=9):
    if not isinstance(seeds, int) or not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    rows, paired = [], []
    for drift in DRIFT:
        for budget in BUDGETS:
            records = {p: [] for p in POLICIES}
            for seed in range(1, seeds + 1):
                world = fixture(seed, drift)
                outcomes = {p: metrics(simulate(world, seed, p, budget)) for p in POLICIES}
                paired.append({"seed": seed, "drift_ninths": drift, "budget": budget,
                               "metrics": outcomes})
                for p, value in outcomes.items():
                    records[p].append(value)
            for p, values in records.items():
                row = {"drift_ninths": drift, "budget": budget, "policy": p}
                for key in values[0]:
                    row[key] = ([mean(v[key][d] for v in values) for d in range(DEPTH)]
                                if key == "accuracy_by_depth"
                                else mean(v[key] for v in values))
                rows.append(row)
    return {"schema": "operation-gnosis-e34-v1", "status": "SIMULATED",
            "authority": "NONE", "seeds": seeds, "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
