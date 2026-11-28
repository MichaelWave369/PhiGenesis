"""E3.2: dependency visibility in finite shared-resource chambers.

This is a bounded policy comparison, not a consciousness model or a claim
about cosmology. No network, external authority, or autonomous deployment.
"""
import argparse
import json
import random
from statistics import mean

MODES = ("blind", "discovered", "inherited")
REGIMES = {"renewable": 9, "scarce": 4, "abundant": 18}
GROUPS, SIZE, CAPACITY, ROUNDS = 41, 9, 36, 36


def fixture(seed, regime):
    """Exogenous stocks, private demands and allocation priorities."""
    if regime not in REGIMES:
        raise ValueError("unknown regime")
    rng = random.Random(seed)
    initial = [rng.randint(18, CAPACITY) for _ in range(GROUPS)]
    rounds = []
    for _ in range(ROUNDS):
        groups = []
        for _ in range(GROUPS):
            order = list(range(SIZE))
            rng.shuffle(order)
            groups.append((tuple(rng.randint(2, 3) for _ in range(SIZE)),
                           tuple(order)))
        rounds.append(tuple(groups))
    return tuple(initial), tuple(rounds)


def simulate(world, regime, mode):
    if mode not in MODES:
        raise ValueError("unknown mode")
    initial, rounds = world
    stocks = list(initial)
    known = [[mode == "inherited"] * SIZE for _ in stocks]
    totals = [0] * (GROUPS * SIZE)
    events = []
    for tick, groups in enumerate(rounds):
        for g, (demands, order) in enumerate(groups):
            before = stocks[g]
            added = min(REGIMES[regime], CAPACITY - before)
            available = before + added
            visibility = tuple(known[g])
            # Same conditional policy in all arms. Unknown stock means
            # private demand only; visible scarcity enables restraint.
            requests = tuple(1 if seen and available < 27 else demand
                             for seen, demand in zip(visibility, demands))
            allocation = [0] * SIZE
            remaining = available
            # Same exogenous order for each matched treatment; distribute
            # one unit per pass before offering additional units.
            for level in range(1, 4):
                for i in order:
                    if remaining and requests[i] >= level:
                        allocation[i] += 1
                        remaining -= 1
            stocks[g] = remaining
            for i, amount in enumerate(allocation):
                totals[g * SIZE + i] += amount
                # Discovery is an explicitly supplied feedback mechanism,
                # not autonomous inference or learned resource policy.
                if mode == "discovered" and amount < requests[i]:
                    known[g][i] = True
            events.append({
                "tick": tick, "group": g, "before": before,
                "added": added, "visible": visibility, "requests": requests,
                "allocation": tuple(allocation), "after": remaining,
                "known_after": tuple(known[g]),
            })
    return {"mode": mode, "regime": regime, "events": events,
            "initial": initial, "final": tuple(stocks), "totals": tuple(totals)}


def metrics(trace):
    events = trace["events"]
    return {
        "consumed": sum(trace["totals"]),
        "minimum_agent_consumption": min(trace["totals"]),
        "zero_allocation_events": sum(a == 0 for e in events for a in e["allocation"]),
        "unmet_request_events": sum(a < r for e in events
                                    for a, r in zip(e["allocation"], e["requests"])),
        "stockout_group_rounds": sum(e["after"] == 0 for e in events),
        "remaining_stock": sum(trace["final"]),
        "visible_observations": sum(sum(e["visible"]) for e in events),
        "restrained_requests": sum(r == 1 for e in events for r in e["requests"]),
        "accepted_regeneration": sum(e["added"] for e in events),
    }


def report(seeds=9):
    if not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    rows = []
    paired = []
    for regime in REGIMES:
        by_mode = {m: [] for m in MODES}
        for seed in range(1, seeds + 1):
            world = fixture(seed, regime)
            outcomes = {m: metrics(simulate(world, regime, m)) for m in MODES}
            for mode, outcome in outcomes.items():
                by_mode[mode].append(outcome)
            paired.append({"seed": seed, "regime": regime, "metrics": outcomes})
        for mode, records in by_mode.items():
            rows.append({"regime": regime, "mode": mode,
                         **{k: mean(r[k] for r in records) for k in records[0]}})
    return {"schema": "interconnected-genesis-e32-v1",
            "status": "SIMULATED", "authority": "NONE",
            "agents": GROUPS * SIZE, "rounds": ROUNDS, "seeds": seeds,
            "rows": rows, "paired": paired}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    args = parser.parse_args()
    print(json.dumps(report(args.seeds), indent=2))
