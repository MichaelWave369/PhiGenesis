"""E4.2: shared-resource, lineage and inquiry integration.

Finite simulation of resource-constrained evidence acquisition, not consciousness,
physical cosmology, or production autonomy.
"""
import argparse
import json
import random
from statistics import mean

if __package__:
    from .operation_henosis_e39 import SIZE, ROUNDS, BUDGET, REGIMES, fixture, graph, peer_slots
    from .operation_nous_e38 import evaluate
else:
    from operation_henosis_e39 import SIZE, ROUNDS, BUDGET, REGIMES, fixture, graph, peer_slots
    from operation_nous_e38 import evaluate

POLICIES = ("fixed_local", "active_local", "active_peer")
LINEAGES = ("reset", "inherit")
SUPPLY = {"scarce": 9, "limited": 18, "abundant": 54}
CAPACITY, INITIAL = 108, 36
BOUNDARIES = (12, 24)


def reserve(available, order):
    """Fair round-robin reservations; unused allocations return after the round."""
    if type(available) is not int or available < 0 or sorted(order) != list(range(SIZE)):
        raise ValueError("invalid reservation")
    grants = [0] * SIZE
    for _ in range(BUDGET):
        for i in order:
            if available:
                grants[i] += 1
                available -= 1
    return tuple(grants)


def inquiry(order, tick, policy, grant, own, get_local, get_peer):
    if policy not in POLICIES or type(grant) is not int or not 0 <= grant <= BUDGET:
        raise ValueError("invalid inquiry")
    # An unfunded participant cannot assert a new conclusion. It may retain
    # its original observation; retention does not create evidence.
    if grant == 0:
        return {"actions": (), "packets": (), "selected": own,
                "decision": None, "supported": False, "cost": 0}
    packets = [own] if own is not None and 0 <= tick - own.tick <= 1 else []
    actions = []
    while len(actions) < grant:
        if not actions:
            kind = "local"
        else:
            state = evaluate(packets, order, tick)
            if policy != "fixed_local" and state[-1]:
                break
            kind = ("peer" if policy == "active_peer" and
                    len(state[2]) == 1 and "peer" not in actions else "local")
        packet = get_local() if kind == "local" else get_peer()
        actions.append(kind)
        if packet is not None and 0 <= tick - packet.tick <= 1:
            packets.append(packet)
    claim, selected, _, _, _, supported = evaluate(packets, order, tick)
    return {"actions": tuple(actions), "packets": tuple(packets),
            "selected": selected, "decision": claim if supported else None,
            "supported": supported, "cost": len(actions)}


def simulate(world, adj, seed, policy, lineage, supply):
    if policy not in POLICIES or lineage not in LINEAGES or supply not in SUPPLY:
        raise ValueError("invalid treatment")
    stock = INITIAL
    memory = (None,) * SIZE
    events, ledger = [], []
    priority = list(range(SIZE))
    random.Random(seed * 100003 + 91).shuffle(priority)
    for tick, (actual, samples, orders, unavailable) in enumerate(world):
        before = stock
        added = min(SUPPLY[supply], CAPACITY - before)
        available = before + added
        order = priority[tick % SIZE:] + priority[:tick % SIZE]
        grants = reserve(available, order)
        if tick in BOUNDARIES and lineage == "reset":
            memory = (None,) * SIZE
        snapshot = memory
        following = []
        for i in range(SIZE):
            slots = peer_slots(adj[i], tick)
            neighbor = slots[0]
            def receive():
                if neighbor is None or i in unavailable or neighbor in unavailable:
                    return None
                return snapshot[neighbor]
            local = iter(samples[i])
            row = inquiry(orders[i], tick, policy, grants[i], snapshot[i],
                          lambda: next(local), receive)
            correct = int(row["decision"] == actual[i])
            wrong = int(row["decision"] is not None and not correct)
            row.update({"tick": tick, "agent": i, "generation": tick // 12,
                        "grant": grants[i], "own": snapshot[i], "neighbor": neighbor,
                        "actual": actual[i], "correct": correct, "wrong": wrong,
                        "net": 3 * correct - 3 * wrong - row["cost"]})
            events.append(row)
            following.append(row["selected"])
        spent = sum(e["cost"] for e in events[-SIZE:])
        reserved = sum(grants)
        stock = available - spent
        ledger.append({"tick": tick, "before": before, "added": added,
                       "available": available, "grants": grants, "reserved": reserved,
                       "spent": spent, "released": reserved - spent, "after": stock})
        memory = tuple(following)
    return {"policy": policy, "lineage": lineage, "supply": supply,
            "events": events, "ledger": ledger, "final": memory}


def metrics(trace):
    events, ledger = trace["events"], trace["ledger"]
    totals = [sum(e["correct"] for e in events if e["agent"] == i) for i in range(SIZE)]
    spent = sum(r["spent"] for r in ledger)
    return {
        "coverage": mean(e["decision"] is not None for e in events),
        "correct_rate": mean(e["correct"] for e in events),
        "wrong_rate": mean(e["wrong"] for e in events),
        "mean_net": mean(e["net"] for e in events),
        "spent": spent, "remaining": ledger[-1]["after"],
        "accepted_supply": sum(r["added"] for r in ledger),
        "stockout_rounds": sum(r["after"] == 0 for r in ledger),
        "unfunded_events": sum(e["grant"] == 0 for e in events),
        "minimum_correct": min(totals),
        "peer_attempts": sum("peer" in e["actions"] for e in events),
        "boundary_correct_rate": mean(e["correct"] for e in events
                                      if e["tick"] in BOUNDARIES),
        "boundary_memory": sum(e["own"] is not None for e in events
                               if e["tick"] in BOUNDARIES),
    }


def report(seeds=9):
    if type(seeds) is not int or not 1 <= seeds <= 30:
        raise ValueError("seeds must be 1..30")
    rows, paired = [], []
    for regime in REGIMES:
        records = {(s, l, p): [] for s in SUPPLY for l in LINEAGES for p in POLICIES}
        for seed in range(201, 201 + seeds):
            world = fixture(seed, regime)
            adj = graph("tiles", seed)
            outcomes = {}
            for (s, l, p), values in records.items():
                result = metrics(simulate(world, adj, seed, p, l, s))
                values.append(result)
                outcomes["/".join((s, l, p))] = result
            paired.append({"seed": seed, "regime": regime, "metrics": outcomes})
        for (s, l, p), values in records.items():
            rows.append({"regime": regime, "supply": s, "lineage": l, "policy": p,
                         **{k: mean(v[k] for v in values) for k in values[0]}})
    return {"schema": "operation-symbiosis-e42-v1", "status": "SIMULATED",
            "authority": "NONE", "seed_range": [201, 200 + seeds],
            "agents": SIZE, "rounds": ROUNDS, "rows": rows, "paired": paired,
            "limitations": ["Fixed shared pool and reservation policy; not emergent economics.",
                            "Generational boundaries replace roles, not autonomous child creation.",
                            "Retention is free and identities are simulator-issued.",
                            "Fixed tile topology; no claim of geometric superiority.",
                            "Support is an uncalibrated heuristic; shared errors can still agree."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2, allow_nan=False))
