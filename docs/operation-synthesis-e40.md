# Operation Synthesis (E4.0)

## Research scope

The E3.2–E3.9 cycle is an exploratory family of finite simulations, not a theory of physical cosmology or an assertion of consciousness. This synthesis preserves the existing experiment implementations and runs their report interfaces against identical seed ranges. It does not fuse the chambers into a production runtime.

## Reproduce

From the repository root, using Python 3.12:

```sh
python -m unittest discover -s tests -p test_operation_synthesis_e40.py -v
python -m experiments.operation_synthesis_e40 --seeds 9 --output synthesis-output
```

The runner supports 1–90 seeds. The default workload contains 305 condition rows, 2,745 condition-seed trials, and 576 environment/budget/seed groups across the eight reports. A trial is one policy/topology/condition run, not a statistically independent replicate.

The GitHub Actions workflow runs the default suite twice at the exact checked-out commit, compares both serialized outputs byte-for-byte, and uploads the report, comparisons and Git HEAD as a 30-day artifact. Local execution writes the same two reports but does not capture the Git HEAD automatically.

- `results.json`: original benchmark reports, matched seed-level observations, source and report SHA-256 digests, signed-direction descriptive contrasts and win/tie/loss counts.
- `comparisons.md`: human-readable comparison table including negative and tied outcomes.
- `git-head.txt`: CI checkout commit.

## Interpretation rules

A positive advantage favors the named candidate; a negative advantage favors its baseline. Comparisons are stratified by the source experiment's environment and budget, where applicable. No cross-experiment pooled accuracy or global winner is calculated. No missing measurements are replaced with estimated data.

The contrasts are selected exploratory comparisons, not preregistered confirmatory hypotheses or statistical significance tests. They are not a complete pairwise comparison of all policies. Shared seed ranges and temporally/spatially related observations do not establish independent replicates. The synthetic cost and reward scales differ between chambers. Results apply only to these supplied environments and decision rules.

## Next gate

Before adding a unified runtime, inspect the generated negative and tied contrasts, confirm reproducibility, and design independent robustness controls: held-out seeds, adaptive/noisy evidence, context transfer, authentication and costs, and randomized topology/label placements. Do not silently discard baseline wins. Cross-repository integration and production readiness are outside E4.0.

No experiment is promoted to production automatically. External authority: NONE.
