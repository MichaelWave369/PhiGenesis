"""E5.0: bounded discovery of useful peer relationships.

Participants select one peer using observed agreement and availability only.
No graph mutation outside this simulation, runtime authority or replication.
"""
import argparse
import json
import random
from fractions import Fraction
from statistics import mean

from .operation_henosis_e39 import SIZE, ROUNDS, BUDGET, REGIMES, fixture
from .operation_nous_e38 import evaluate

POLICIES = ("local", "fixed", "random", "adaptive")
WINDOW = 4
SEED_START = 301


def priorities(seed, tick, agent):
    candidates = [j for j in range(SIZE) if j != agent]
    random.Random(seed * 1000003 + tick * 1009 + agent).shuffle(candidates)
    return tuple(candidates)


def choose(policy, fixed, order, history, tick):
    """Select before reading any current observation; no environmental truth.

    History is per candidate, containing bounded binary agreement outcomes;
    missing replies count as unsuccessful attempts.
    """
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    if policy == "local":
        return None, 0
    if policy == "fixed":
        return fixed, 0
    if policy == "random" or tick % 3 == 0:
        return order[0], 0
    # Laplace-smoothed observed agreement/availability, not calibrated truth.
    def score(j):
        entries = history[j]
        return Fraction(sum(entries) + 1, len(entries) + 2)
    return max(order, key=score), len(order)


def update(history, peer, packet, local):
    if peer is None:
        return history
    rows = list(history)
    rows[peer] = (rows[peer] + (int(packet is not None and
                                   packet.value == local.value),))[-WINDOW:]
    return tuple(rows)


def simulate(world, seed, policy):
    if policy not in POLICIES:
        raise ValueError("invalid policy")
    fixed = tuple(priorities(seed, 0, i)[0] for i in range(SIZE))
    histories = tuple(tuple(() for _ in range(SIZE)) for _ in range(SIZE))
    published = (None,) * SIZE
    events = []
    for tick, (truth, samples, orders, unavailable) in enumerate(world):
        following = []
        for i in range(SIZE):
            history = histories[i]
            order = priorities(seed, tick, i)
            peer, scored = choose(policy, fixed[i], order, history, tick)
            # Exactly three acquisition attempts, even when a reply is absent.
            local = samples[i][:3 if peer is None else 2]
            packet = (published[peer] if peer is not None and
                      peer not in unavailable and i not in unavailable else None)
            packets = local + ((packet,) if packet is not None else ())
            claim, selected, _, _, _, supported = evaluate(packets, orders[i], tick)
            decision = claim if supported else None
            correct = int(decision == truth[i])
            wrong = int(decision is not None and not correct)
            next_history = update(history, peer, packet, local[0]) if policy == "adaptive" else history
            events.append({
                "tick": tick, "agent": i, "peer": peer, "order": order,
                "history": history, "history_after": next_history,
                "local": local, "reply": packet, "packets": packets,
                "selected": selected, "decision": decision, "actual": truth[i],
                "correct": correct, "wrong": wrong, "cost": BUDGET,
                "candidate_scores": scored, "net": 3 * correct - 3 * wrong - BUDGET,
                # Evaluator-only quantities; never supplied to choose or update.
                "context_match": peer is not None and truth[i] == truth[peer],
                "reply_correct": packet is not None and packet.value == truth[i],
            })
            following.append(next_history)
        histories = tuple(following)
        # Publish only original observations; no recursive copying of claims.
        published = tuple(row[0] for row in samples)
    return {"policy": policy, "events": events, "history": histories}


def metrics(trace):
    events = trace["events"]
    reads = [e for e in events if e["peer"] is not None]
    switches = sum(e["peer"] != events[k - SIZE]["peer"]
                   for k, e in enumerate(events) if k >= SIZE)
    return {"coverage": mean(e["decision"] is not None for e in events),
            "correct_rate": mean(e["correct"] for e in events),
            "wrong_rate": mean(e["wrong"] for e in events),
            "mean_net": mean(e["net"] for e in events),
            "acquisition_units": sum(e["cost"] for e in events),
            "peer_attempts": len(reads),
            "peer_replies": sum(e["reply"] is not None for e in reads),
            "context_match_rate": mean(e["context_match"] for e in reads) if reads else None,
            "reply_correct_per_attempt": mean(e["reply_correct"] for e in reads) if reads else None,
            "switches": switches,
            "candidate_scores": sum(e["candidate_scores"] for e in events),
            "late_correct_rate": mean(e["correct"] for e in events if e["tick"] >= 24)}


def report(seeds=9):
    if type(seeds) is not int or not 1 <= seeds <= 30:
        raise ValueError("seeds must be 1..30")
    rows, paired = [], []
    for regime in REGIMES:
        records = {p: [] for p in POLICIES}
        for seed in range(SEED_START, SEED_START + seeds):
            world = fixture(seed, regime)
            outcomes = {p: metrics(simulate(world, seed, p)) for p in POLICIES}
            paired.append({"seed": seed, "regime": regime, "metrics": outcomes})
            for p, value in outcomes.items():
                records[p].append(value)
        for p, values in records.items():
            row = {"regime": regime, "policy": p}
            for key in values[0]:
                valid = [v[key] for v in values if v[key] is not None]
                row[key] = mean(valid) if valid else None
            rows.append(row)
    return {"schema": "operation-emergence-e50-v1", "status": "SIMULATED",
            "authority": "NONE", "seed_range": [SEED_START, SEED_START + seeds - 1],
            "agents": SIZE, "rounds": ROUNDS, "rows": rows, "paired": paired,
            "limitations": ["All other participants are supplied as candidate identities.",
                            "One directed read relationship per round; no persistent graph protocol.",
                            "Agreement is a noisy proxy for useful evidence, not truth.",
                            "Fixed exploration schedule and history window are authored.",
                            "Missing replies and disagreement receive the same score.",
                            "Selection compute and history storage are not charged as acquisitions.",
                            "No endogenous child creation, runtime execution or general intelligence claim."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    print(json.dumps(report(parser.parse_args().seeds), indent=2, allow_nan=False))
