# Stability and Repeatability Validation

A professional cryptographic assessment must distinguish a one-off observation from a stable result. Every final finding must include a `stability` record and must reach `CONFIRMED`.

## Minimum repetition policy

- `DETERMINISTIC`: at least 3 clean repetitions. Successful stdout/stderr hashes must be identical unless the harness intentionally emits volatile metadata, in which case normalize that metadata before validation.
- `STOCHASTIC`: at least 30 independent seeds or independently generated keys/messages. Report successes, failures, success rate, runtime mean, standard deviation, minimum and maximum.
- `ESTIMATOR`: at least 2 clean repetitions of the pinned estimator wrapper. Output must be deterministic. Security-strength conclusions must also cover all applicable attack families; repetition does not replace attack-family coverage.
- `SIDE_CHANNEL`: at least 5 independent measurement batches. Each batch must contain enough traces for the chosen statistical test. Preserve raw samples and batch-level statistics.
- `FUZZING`: at least 3 independent campaigns with distinct seeds/corpora. Preserve crashes, minimized inputs and campaign summaries.
- `FORMAL`: at least 2 clean runs of the pinned proof/counterexample checker. Output must be deterministic.

These are floors, not targets. Increase repetitions when confidence intervals are wide, success probability is low, failures are intermittent, or the claim is high impact.

## Stability states

- `NOT_RUN`: no repeated validation has been executed.
- `RUNNING`: repeated validation is incomplete.
- `UNSTABLE`: observations disagree or fail the acceptance rule.
- `STABLE`: repeated observations are consistent, but an independent confirmation is still pending where required.
- `CONFIRMED`: repetition policy and acceptance criteria are satisfied and all required evidence is preserved.

## Required manifest fields

Each final finding must contain:

```json
{
  "stability": {
    "status": "CONFIRMED",
    "mode": "STOCHASTIC",
    "required_runs": 30,
    "completed_runs": 30,
    "independent_seeds": 30,
    "successes": 29,
    "failures": 1,
    "success_rate": 0.9666666667,
    "mean_runtime_seconds": 1.23,
    "stddev_runtime_seconds": 0.07,
    "min_runtime_seconds": 1.11,
    "max_runtime_seconds": 1.38,
    "deterministic_output_consistent": false,
    "seed_strategy": {"zh": "...", "en": "..."},
    "acceptance_criterion": {"zh": "...", "en": "..."},
    "summary": {"zh": "...", "en": "..."},
    "environment_fingerprint": {},
    "evidence_files": ["evidence/stability/DESIGN-001/stability_result.json"],
    "run_records": []
  }
}
```

Every `run_records` item must preserve run id, seed where applicable, command, exit code, success flag, runtime, output hashes and evidence paths.

## Independent confirmation for Severe and High findings

A `Severe` or `High` finding must also include `cross_validation` with:

- `status: CONFIRMED`;
- a second method or independently implemented checker;
- `independent_from_primary: true`;
- bilingual method and result descriptions;
- evidence files.

Examples include reference-verifier confirmation of a forged signature produced by a separate attack harness, an independent parameter parser cross-checking estimator inputs, or a second implementation reproducing the same parser/verification discrepancy.

## Full-parameter versus reduced-instance evidence

Repeated success on a reduced instance remains `REDUCED_INSTANCE`. It does not upgrade to a full-parameter break merely because it is stable. A full-parameter claim requires evidence on the claimed parameter set or a separately justified concrete-cost conclusion.

## Recommended runner

Use `scripts/run_stability_suite.py` to execute a reproduction command repeatedly. The runner exports `CODEBASED_RUN_INDEX` and `CODEBASED_SEED` to each repetition and preserves stdout/stderr for every run. Harnesses that use randomness should consume `CODEBASED_SEED` so runs are independently reproducible.
