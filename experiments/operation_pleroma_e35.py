"""E3.5: bounded peer exchange with local verification.

No network access, real authority, authenticated identities or cosmology claim.
"""
import argparse
import json
import random
from statistics import mean

SIZE, ROUNDS = 9, 36
CHANNELS = (0, 1, 2)
POLICIES = ("independent", "peer_trust", "peer_verify", "adaptive")
REGIMES = ("shared", "heterogeneous", "shock", "misleading")
BUDGETS = (1, 2, 3)


def fixture(seed, regime):
    if regime not in REGIMES:
        raise ValueError("invalid regime")
    rng = random.Random(seed)
    truth = rng.randrange(3)
    rounds = []
    for tick in range(ROUNDS):
        if regime == "shock" and tick in (12, 24):
            truth = (truth + 1) % 3
        actual = tuple((truth + i % 3) % 3 if regime == "heterogeneous" else truth
                       for i in range(SIZE))
        orders = []
        for _ in range(SIZE):
            order = list(CHANNELS)
            rng.shuffle(order)
            orders.append(tuple(order))
        rounds.append((actual, tuple(orders)))
    return tuple(rounds)


def plan(policy, budget, history, tick):
    """History contains only directly checked peer claims."""
    hits, audits = history
    if policy == "independent":
        return False, True
    if policy == "peer_trust":
        return True, False
    if policy == "peer_verify":
        return True, True
    if policy != "adaptive":
        raise ValueError("invalid policy")
    if budget >= 2 and (audits < 2 or tick % 6 == 0):
        return True, True
    if (hits + 1) / (audits + 2) >= 0.8 and budget >= 2:
        return True, True
    return False, True


def decide(order, budget, retrieve, verify, get_peer, probe):
    """Peer retrieval and every probe cost one unit of the same budget."""
    if budget not in BUDGETS:
        raise ValueError("invalid budget")
    candidates = list(order)
    prior = get_peer() if retrieve else None
    if retrieve:
        candidates.remove(prior)
        candidates.insert(0, prior)
        budget -= 1
    evidence = []
    while verify and budget and len(candidates) > 1:
        candidate = candidates[0]
        hit = probe(candidate)
        evidence.append((candidate, hit))
        budget -= 1
        if hit:
            break
        candidates.pop(0)
    return candidates[0], prior, tuple(evidence)


def simulate(world, regime, policy, budget):
    if regime not in REGIMES or policy not in POLICIES or budget not in BUDGETS:
        raise ValueError("invalid treatment")
    # Identical initial claims in every arm; no free ground truth.
    claims = tuple(order[0] for order in world[0][1])
    initial = claims
    histories = [(0, 0)] * SIZE
    events = []
    for tick, (actuals, orders) in enumerate(world):
        # Synchronous frozen snapshot prevents intra-round truth leakage.
        published = tuple((claim + 1) % 3 if regime == "misleading" and i in (0, 3, 6)
                          else claim for i, claim in enumerate(claims))
        next_claims, next_histories = [], []
        for i in range(SIZE):
            peer = (i - 1) % SIZE
            history = histories[i]
            retrieve, verify = plan(policy, budget, history, tick)
            claim, prior, probes = decide(
                orders[i], budget, retrieve, verify,
                lambda: published[peer], lambda c: c == actuals[i])
            hits, audits = history
            for candidate, hit in probes:
                if prior is not None and candidate == prior:
                    hits += int(hit)
                    audits += 1
            cost = int(retrieve) + len(probes)
            correct = int(claim == actuals[i])
            events.append({"tick": tick, "agent": i, "peer": peer if retrieve else None,
                           "snapshot": published, "history": history,
                           "history_after": (hits, audits), "retrieve": retrieve,
                           "verify": verify, "prior": prior, "probes": probes,
                           "claim": claim, "actual": actuals[i], "correct": correct,
                           "cost": cost, "net": 3 * correct - cost})
            next_claims.append(claim)
            next_histories.append((hits, audits))
        claims, histories = tuple(next_claims), next_histories
    return {"policy": policy, "budget": budget, "regime": regime,
            "initial": initial, "events": events, "final": claims}


def metrics(trace):
    events = trace["events"]
    return {
        "accuracy": mean(e["correct"] for e in events),
        "mean_cost": mean(e["cost"] for e in events),
        "mean_net": mean(e["net"] for e in events),
        "retrieval_rate": mean(e["retrieve"] for e in events),
        "incorrect_peer_acceptances": sum(e["prior"] is not None and
                                          e["claim"] == e["prior"] and not e["correct"]
                                          for e in events),
        "revisions": sum(e["prior"] is not None and e["prior"] != e["claim"] for e in events),
        "audits": sum(e["history_after"][1] - e["history"][1] for e in events),
        "accuracy_by_epoch": [mean(e["correct"] for e in events if e["tick"] // 12 == epoch)
                              for epoch in range(3)],
        "wrong_unanimity_rounds": sum(len({e["claim"] for e in events[t * SIZE:(t+1)*SIZE]}) == 1
                                      and not any(e["correct"] for e in events[t * SIZE:(t+1)*SIZE])
                                      for t in range(ROUNDS)),
    }


def report(seeds=9):
    if not isinstance(seeds, int) or not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    rows, paired = [], []
    for regime in REGIMES:
        for budget in BUDGETS:
            records = {p: [] for p in POLICIES}
            for seed in range(1, seeds + 1):
                world = fixture(seed, regime)
                outcomes = {p: metrics(simulate(world, regime, p, budget)) for p in POLICIES}
                paired.append({"seed": seed, "regime": regime, "budget": budget,
                               "metrics": outcomes})
                for p, result in outcomes.items():
                    records[p].append(result)
            for p, values in records.items():
                row = {"regime": regime, "budget": budget, "policy": p}
                for key in values[0]:
                    row[key] = ([mean(v[key][i] for v in values) for i in range(3)]
                                if key == "accuracy_by_epoch" else mean(v[key] for v in values))
                rows.append(row)
    return {"schema": "operation-pleroma-e35-v1", "status": "SIMULATED",
            "authority": "NONE", "agents": SIZE, "rounds": ROUNDS,
            "seeds": seeds, "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
