"""E4.0: reproducible synthesis of the existing E3.2–E3.9 experiments.

Run from the repository root: python -m experiments.operation_synthesis_e40
No architecture is promoted automatically; every comparison is descriptive.
"""
import argparse
import hashlib
import importlib
import json
import platform
from pathlib import Path
from statistics import mean, median

EXPERIMENTS = (
    ("E3.2", "interconnected_genesis_e32", 9, 3),
    ("E3.3", "operation_sophia_e33", 48, 16),
    ("E3.4", "operation_gnosis_e34", 64, 16),
    ("E3.5", "operation_pleroma_e35", 48, 12),
    ("E3.6", "operation_logos_e36", 16, 4),
    ("E3.7", "operation_aletheia_e37", 20, 4),
    ("E3.8", "operation_nous_e38", 20, 4),
    ("E3.9", "operation_henosis_e39", 80, 5),
)
# Each comparison is (experiment, candidate, baseline, metric, direction).
# Direction +1 means higher is better; -1 means lower is better.
CONTRASTS = (
    ("E3.2", "inherited", "blind", "stockout_group_rounds", -1),
    ("E3.2", "discovered", "blind", "zero_allocation_events", -1),
    ("E3.2", "inherited", "blind", "consumed", 1),
    ("E3.2", "inherited", "blind", "minimum_agent_consumption", 1),
    ("E3.3", "preserved", "forgotten", "accuracy", 1),
    ("E3.3", "preserved", "forgotten", "mean_net", 1),
    ("E3.3", "recoverable", "forgotten", "mean_net", 1),
    ("E3.4", "adaptive", "independent", "mean_net", 1),
    ("E3.4", "adaptive", "trust", "mean_net", 1),
    ("E3.4", "adaptive", "verify", "mean_net", 1),
    ("E3.5", "adaptive", "independent", "mean_net", 1),
    ("E3.5", "peer_verify", "peer_trust", "accuracy", 1),
    ("E3.6", "peer_unique", "peer_raw", "accuracy", 1),
    ("E3.6", "peer_unique", "self_memory", "accuracy", 1),
    ("E3.7", "peer_fresh", "peer_unique", "accuracy", 1),
    ("E3.7", "peer_grouped", "peer_fresh", "accuracy", 1),
    ("E3.7", "peer_grouped", "local", "accuracy", 1),
    ("E3.8", "active_selective", "active_forced", "wrong_rate", -1),
    ("E3.8", "active_selective", "active_forced", "correct_rate", 1),
    ("E3.8", "active_selective", "active_forced", "mean_net", 1),
    ("E3.8", "active_selective", "local_selective", "mean_net", 1),
    ("E3.8", "active_selective", "local_selective", "coverage", 1),
    ("E3.9", "tiles/active_selective", "rewired/active_selective", "mean_net", 1),
    ("E3.9", "tiles/fresh", "rewired/fresh", "correct_rate", 1),
    ("E3.9", "tiles/grouped", "rewired/grouped", "correct_rate", 1),
    ("E3.9", "tiles/local", "rewired/local", "correct_rate", 1),
    ("E3.9", "tiles/active_selective", "tiles/local", "mean_net", 1),
)
EPS = 1e-12


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False) + "\n"


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def outcome(row, name):
    if "outcomes" in row:
        topology, policy = name.split("/")
        return row["outcomes"][topology]["metrics"][policy]
    return row["metrics"][name]


def compare(report, candidate, baseline, metric, direction):
    """Paired seed-level deltas, stratified by environment and budget."""
    if direction not in (-1, 1):
        raise ValueError("direction")
    groups = {}
    for row in report["paired"]:
        context = tuple(sorted((k, v) for k, v in row.items()
                               if k not in ("seed", "metrics", "outcomes")))
        a = outcome(row, candidate)[metric]
        b = outcome(row, baseline)[metric]
        if a is None or b is None:
            raise ValueError("undefined primary comparison")
        groups.setdefault(context, []).append((row["seed"], a, b))
    results = []
    for context, pairs in sorted(groups.items()):
        if len(pairs) != report["seeds"] or {p[0] for p in pairs} != set(range(1, report["seeds"] + 1)):
            raise ValueError("incomplete or duplicate seed pairing")
        deltas = [(a - b) * direction for _, a, b in pairs]
        avg = mean(deltas)
        results.append({
            "context": dict(context), "candidate": candidate, "baseline": baseline,
            "metric": metric, "direction": direction, "seeds": len(pairs),
            "candidate_mean": mean(a for _, a, _ in pairs),
            "baseline_mean": mean(b for _, _, b in pairs),
            "mean_advantage": avg, "median_advantage": median(deltas),
            "min_advantage": min(deltas), "max_advantage": max(deltas),
            "wins": sum(d > EPS for d in deltas),
            "ties": sum(abs(d) <= EPS for d in deltas),
            "losses": sum(d < -EPS for d in deltas),
            "finding": "positive" if avg > EPS else "negative" if avg < -EPS else "tie",
        })
    return results


def validate_report(report, seeds, rows, pairs):
    if (report["status"], report["authority"], report["seeds"]) != ("SIMULATED", "NONE", seeds):
        raise ValueError("invalid report metadata")
    if len(report["rows"]) != rows or len(report["paired"]) != pairs * seeds:
        raise ValueError("incomplete report")
    seen = set()
    for row in report["paired"]:
        key = tuple(sorted((k, v) for k, v in row.items()
                           if k not in ("metrics", "outcomes")))
        if key in seen or row["seed"] not in range(1, seeds + 1):
            raise ValueError("invalid paired row")
        seen.add(key)
    canonical(report)  # reject non-finite or unserializable output


def run(seeds=9):
    if type(seeds) is not int or not 1 <= seeds <= 90:
        raise ValueError("seeds must be 1..90")
    reports, sources = {}, {}
    for name, module, rows, pairs in EXPERIMENTS:
        obj = importlib.import_module("experiments." + module)
        report = obj.report(seeds)
        validate_report(report, seeds, rows, pairs)
        reports[name] = report
        sources[name] = {"module": module,
                         "source_sha256": hashlib.sha256(Path(obj.__file__).read_bytes()).hexdigest(),
                         "report_sha256": digest(report)}
    comparisons = []
    for name, candidate, baseline, metric, direction in CONTRASTS:
        comparisons.extend({"experiment": name, **row}
                           for row in compare(reports[name], candidate, baseline, metric, direction))
    return {"schema": "operation-synthesis-e40-v1", "status": "SIMULATED",
            "authority": "NONE", "seeds": seeds, "python": platform.python_version(),
            "sources": sources, "reports": reports, "comparisons": comparisons,
            "finding_counts": {kind: sum(c["finding"] == kind for c in comparisons)
                               for kind in ("positive", "negative", "tie")},
            "limitations": ["Descriptive exploratory paired comparisons, not significance tests.",
                            "Metrics and conditions are not commensurate across experiments.",
                            "Shared seeds and dependent observations are not independent replications.",
                            "No automated promotion or cosmology/consciousness inference."]}


def markdown(result):
    lines = ["# Operation Synthesis E4.0", "",
             f"Seed count: {result['seeds']}; simulated; authority NONE.", "",
             "These are descriptive matched-seed comparisons, not statistical significance.",
             "Positive advantage favors the candidate; negative favors the baseline.", "",
             "| Experiment | Context | Candidate | Baseline | Metric | Mean advantage | W/T/L | Finding |",
             "|---|---|---|---|---|---:|---|---|"]
    for row in result["comparisons"]:
        context = ", ".join(f"{k}={v}" for k, v in row["context"].items())
        lines.append(f"| {row['experiment']} | {context} | {row['candidate']} | "
                     f"{row['baseline']} | {row['metric']} | {row['mean_advantage']:.6g} | "
                     f"{row['wins']}/{row['ties']}/{row['losses']} | {row['finding']} |")
    lines += ["", "## Limitations", ""] + ["- " + x for x in result["limitations"]]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=9)
    parser.add_argument("--output", type=Path, default=Path("synthesis-output"))
    args = parser.parse_args()
    result = run(args.seeds)
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "results.json").write_text(canonical(result), encoding="utf-8")
    (args.output / "comparisons.md").write_text(markdown(result), encoding="utf-8")
    print(json.dumps({"finding_counts": result["finding_counts"],
                      "comparisons": len(result["comparisons"]),
                      "sources": result["sources"]}, indent=2))


if __name__ == "__main__":
    main()
