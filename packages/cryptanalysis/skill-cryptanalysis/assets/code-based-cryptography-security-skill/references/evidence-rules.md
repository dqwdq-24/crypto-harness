# Evidence, Reproduction, Finding Classification, and Verdict Rules

## Evidence types

Use one or more of: `FORMAL_PROOF`, `COUNTEREXAMPLE`, `SYMBOLIC_TRACE`, `EXACT_COMPUTATION`, `EXECUTABLE_TEST`, `ESTIMATOR`, `STATIC_ANALYSIS`, `DYNAMIC_ANALYSIS`, `FUZZING`, `SIDE_CHANNEL_MEASUREMENT`, `SOURCE_AUDIT`, `MANUAL_ANALYSIS`, `NOT_RUN`.

## Affected layers

`PROOF`, `ALGORITHM_SPEC`, `CONSTRUCTION`, `PARAMETERS`, `IMPLEMENTATION`, `EXTERNAL_THEOREM`.

## Attack objectives

Prefer one of:

- `KEY_RECOVERY`
- `SIGNATURE_FORGERY`
- `KEM_CCA`
- `KEX_AKE`
- `SECURITY_STRENGTH`
- `SIDE_CHANNEL`
- `RANDOMNESS`
- `CANONICALITY`
- `CORRECTNESS`
- `PROOF_SOUNDNESS`
- `IMPLEMENTATION_SAFETY`
- `OTHER`

## Exploitability

- `NOT_APPLICABLE`
- `NOT_ESTABLISHED`
- `PLAUSIBLE`
- `DEMONSTRATED`

`DEMONSTRATED` requires a reproduction that actually executed and shows the claimed effect within its stated scope.

## Reproduction evidence

Each finding must provide source code/verifier input, exact command, prerequisites, expected result, actual result, and evidence files. The code embedded in the report must be the same code materialized under `repro/<FINDING-ID>/`.

A reduced/toy attack may demonstrate a structural weakness but cannot by itself establish a full-parameter break. Pair it with full-parameter security estimation and label the scope `REDUCED_INSTANCE`.

For a parameter/security-strength finding, a deterministic estimator wrapper is valid reproduction code if it pins the tool/version/commit and all input parameters.

For a proof finding, a minimal formal-verifier file, counterexample search, or deterministic checker for the failed premise is valid reproduction.

## Four-level severity

| Value | 中文 | Meaning |
|---|---|---|
| `Severe` | 严重 | Demonstrated or strongly evidenced failure of a core security goal on in-scope full parameters/real implementation, or concrete security catastrophically below the stated target. |
| `High` | 高 | Concrete weakness materially reduces security or plausibly enables a core break under relevant conditions. |
| `Medium` | 中 | Substantive weakness, proof/model gap, parameter concern, leakage signal, or implementation flaw requiring remediation, without evidence of a full core break. |
| `Low` | 低 | Limited-impact issue, hardening deficiency, narrow misuse case, or assurance gap. |

Do not use `Critical`, `Informational`, or A-E grading. Do not assign `Severe` from toy-instance success alone.

## Estimator discipline

Record estimator version/commit, attack variant, complete parameter input, secret/error distributions, success probability, cost model, time, memory and quantum interpretation. Name the attack achieving the minimum reproduced cost.

## Tool evidence

For executed tools record tool ID/version, command, working directory, exit code, summary, raw log path and relevant evidence files. Exit code zero alone is not a security result.

## Stability evidence

A single successful reproduction is candidate evidence, not a final confirmed finding. Apply `references/stability-validation.md`. Preserve every repetition, including failures and contradictory runs. Final findings require `CONFIRMED` stability.

For `Severe` and `High` findings, require an independent confirmation path in addition to the primary reproduction. The second path must not simply invoke the same attack code with a different wrapper.

Negative priority-track conclusions also require confirmed campaigns for each parameter set. Do not infer safety from absence of a finding without test coverage evidence.


## Tool-execution evidence gate

`MANUAL_ANALYSIS` and `SOURCE_AUDIT` may support a finding but cannot by themselves satisfy a required assessment capability. Final design coverage requires executed external code-based estimation evidence; final proof coverage for claimed reductions requires a scheme-specific formal-verifier run; final code coverage requires executed static-analysis, sanitizer/dynamic-analysis, and fuzzing evidence. Tool installation smoke tests prove availability only and must never be cited as scheme-specific verification.
