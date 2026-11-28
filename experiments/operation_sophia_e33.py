"""E3.3 Operation Sophia: recursive transmission of dependency models.

Synthetic, finite, CPU-local experiment. No real authority or cosmology claim.
"""
import argparse
import json
import random
from statistics import mean

MODES = ("forgotten", "recoverable", "preserved")
DRIFT = (0, 3, 6, 9)  # out of nine
BUDGETS = (0, 1, 2, 3)
CHANNELS = (0, 1, 2)
DEPTH, CHILDREN = 4, 3


def fixture(seed, drift):
    if drift not in DRIFT:
        raise ValueError("invalid drift")
    rng = random.Random(seed)
    nodes = [(None, 0, rng.randrange(3))]
    for parent in range((CHILDREN ** DEPTH - 1) // (CHILDREN - 1)):
        _, depth, truth = nodes[parent]
        for _ in range(CHILDREN):
            change = rng.randrange(9)
            alternative = rng.randrange(2)
            actual = tuple(c for c in CHANNELS if c != truth)[alternative] if change < drift else truth
            nodes.append((parent, depth + 1, actual))
    return tuple(nodes)


def choose(prior, budget, probe):
    """Pure policy: observes only an optional claim and charged binary probes."""
    candidates = list(CHANNELS)
    if prior is not None:
        candidates.remove(prior)
        candidates.insert(0, prior)
    evidence = []
    while budget and len(candidates) > 1:
        candidate = candidates[0]
        hit = probe(candidate)
        evidence.append((candidate, hit))
        budget -= 1
        if hit:
            return candidate, tuple(evidence)
        candidates.pop(0)
    return candidates[0], tuple(evidence)


def simulate(world, mode, budget):
    if mode not in MODES or budget not in BUDGETS:
        raise ValueError("invalid treatment")
    # Root knowledge is supplied by the experimenter, not discovered.
    records = {0: world[0][2]}
    events = []
    for node, (parent, depth, actual) in enumerate(world[1:], 1):
        prior = None
        retrieval = transfer = 0
        if mode == "preserved":
            prior = records[parent]
            transfer = 1
        elif mode == "recoverable" and budget:
            prior = records[parent]
            retrieval = 1
        claim, probes = choose(prior, budget - retrieval, lambda c: c == actual)
        records[node] = claim
        correct = int(claim == actual)
        cost = len(probes) + retrieval + transfer
        events.append({
            "node": node, "parent": parent, "depth": depth,
            "prior": prior, "source": parent if prior is not None else None,
            "probes": probes, "claim": claim, "actual": actual,
            "correct": correct, "retrieval": retrieval, "transfer": transfer,
            "cost": cost, "net": 3 * correct - cost,
        })
    return {"mode": mode, "budget": budget, "events": events,
            "root_claim": records[0]}


def metrics(trace):
    events = trace["events"]
    return {
        "accuracy": mean(e["correct"] for e in events),
        "mean_cost": mean(e["cost"] for e in events),
        "mean_net": mean(e["net"] for e in events),
        "prior_coverage": mean(e["prior"] is not None for e in events),
        "stale_prior_rate": (sum(e["prior"] != e["actual"] for e in events
                                 if e["prior"] is not None)
                             / sum(e["prior"] is not None for e in events)
                             if any(e["prior"] is not None for e in events) else None),
        "accuracy_by_depth": [mean(e["correct"] for e in events if e["depth"] == d)
                              for d in range(1, DEPTH + 1)],
        "probe_count": sum(len(e["probes"]) for e in events),
    }


def report(seeds=9):
    if not isinstance(seeds, int) or not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    paired = []
    rows = []
    for drift in DRIFT:
        for budget in BUDGETS:
            by_mode = {mode: [] for mode in MODES}
            for seed in range(1, seeds + 1):
                world = fixture(seed, drift)
                outcomes = {mode: metrics(simulate(world, mode, budget)) for mode in MODES}
                paired.append({"seed": seed, "drift_ninths": drift,
                               "budget": budget, "metrics": outcomes})
                for mode, outcome in outcomes.items():
                    by_mode[mode].append(outcome)
            for mode, records in by_mode.items():
                row = {"drift_ninths": drift, "budget": budget, "mode": mode}
                for key in records[0]:
                    values = [r[key] for r in records]
                    if key == "accuracy_by_depth":
                        row[key] = [mean(v[d] for v in values) for d in range(DEPTH)]
                    else:
                        valid = [v for v in values if v is not None]
                        row[key] = mean(valid) if valid else None
                rows.append(row)
    return {"schema": "operation-sophia-e33-v1", "status": "SIMULATED",
            "authority": "NONE", "seeds": seeds, "depth": DEPTH,
            "children_per_parent": CHILDREN, "descendants": 120,
            "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2))
