# Issue Classification and Reader Verdicts

Use this reference whenever a proof fails, a counterexample is found, pseudocode is partial, or the user asks whether a paper or algorithm has a security problem.

## 1. Keep two axes separate

`status` answers whether a formal obligation was established. `affected_layer` and `exploitability` answer what the result means in practice. Never derive one axis mechanically from another.

Also record `evidence_type`: `FORMAL_PROOF`, `COUNTEREXAMPLE`, `SYMBOLIC_TRACE`, `EXACT_COMPUTATION`, `EXECUTABLE_TEST`, `ESTIMATOR`, `SOURCE_AUDIT`, `MANUAL_ANALYSIS`, or `NOT_RUN`. This prevents a reproduced estimator number from being presented with the assurance of a theorem-prover result.

### Affected layer

- `PROOF`: a theorem statement, game hop, reduction, probability bound, or proof argument.
- `ALGORITHM_SPEC`: paper pseudocode or prose semantics, including undefined operations and conflicting branches.
- `CONSTRUCTION`: the mathematical scheme/protocol itself fails its stated correctness or security experiment, independent of how its proof was written.
- `IMPLEMENTATION`: executable code, APIs, control flow, error handling, timing, memory, or deployment behavior.
- `PARAMETERS`: concrete attack-cost estimates and claimed security levels.
- `EXTERNAL_THEOREM`: an imported theorem or transform whose hypotheses do not match.

### Exploitability

- `NOT_APPLICABLE`: the finding concerns proof logic or parameters and is not itself an implementation exploit.
- `NOT_ESTABLISHED`: an implementation-relevant risk exists, but no observable or exploitable execution path has been shown.
- `PLAUSIBLE`: a concrete implementation path and attacker influence are identified, but no complete exploit has been demonstrated.
- `DEMONSTRATED`: a reproducible attack, leakage, key recovery, forgery, distinguishing attack, or availability failure is evidenced.

Use only the controlled `issue_class` values enforced by `audit_manifest.py`, including `INVALID_REDUCTION`, `COUNTEREXAMPLE`, `MISSING_TERMINAL_TERM`, `DOMAIN_MISMATCH`, `PARTIAL_FUNCTION`, `SOURCE_CONFLICT`, `MODEL_MISMATCH`, `UNMET_THEOREM_PRECONDITION`, `ESTIMATOR_ONLY`, and `IMPLEMENTATION_BUG`. Use `OTHER` only with a precise `issue_class_detail`.

## 2. Counterexample scope rule

For every counterexample, record:

1. the exact formal proposition refuted;
2. the smallest source claim that proposition represents;
3. which broader claims depend on it;
4. which broader claims do not logically follow as refuted;
5. whether the counterexample is reachable in the real algorithm or only in an abstract model.

Use wording such as:

> Rocq refutes lemma L under model M. This invalidates the cited proof step. It does not by itself demonstrate an attack on construction C.

Do not write “Rocq disproved the algorithm” unless the formal proposition is an end-to-end executable security property and the counterexample maps to a valid real-world execution.

## 3. Algorithm correctness audit

Before proving algebraic correctness, check totality.

1. Enumerate legal honest inputs, malformed inputs accepted by the interface, and adversarially influenced values.
2. For every branch, verify that each inverse, division, index, decode, and cast is defined before it is used.
3. Check zero, non-unit, boundary, rejection, retry, and failure-symbol cases explicitly.
4. Prove the intended correctness equation in every accepted branch.
5. Define behavior outside the correctable domain: reject, return failure, or continue with a proved fallback.

Moving a zero test before an inverse can repair the zero branch without changing the intended mathematics. It does not automatically totalize arbitrary nonzero non-units; those require an invertibility check or explicit failure behavior.

Classify a source-level undefined operation as `ALGORITHM_SPEC/PARTIAL_FUNCTION`. Escalate to `IMPLEMENTATION/IMPLEMENTATION_BUG` only after inspecting code or a faithfully executable reference implementation. Escalate exploitability only with evidence of attacker control and observable impact.

## 4. Game-change discipline

- `G0` must represent the real algorithm and security experiment.
- An intermediate game may change computation, sampling, or branch behavior only when an explicit reduction, equality proof, or statistical-distance bound connects it to the previous game.
- An ideal game need not be deployable code; it is a proof object, not an algorithm revision.
- If a game silently repairs an undefined branch of the source algorithm, report a model gap unless equivalence on every reachable real execution is proved.

For each adjacent pair, preserve:

`|Pr[Gi wins] - Pr[Gi+1 wins]| <= loss_i`.

The final bound must retain `terminal_advantage` until it is proved exactly zero or bounded explicitly. “Negligible” is not zero and cannot be dropped from a concrete advantage expression.

## 5. Distribution-domain audit

Whenever a proof replaces one distribution with another, check:

- exact carrier set: additive ring, multiplicative group, unit group, quotient, or conditioned subset;
- closure of the operation used by the hop;
- probability of rejected or non-unit samples;
- normalization factor introduced by conditioning;
- whether deterministic post-processing preserves equality or only contracts statistical distance.

A deterministic map can only guarantee that output distance is no greater than input distance. It does not turn distinct input distributions into identical distributions without a separate proof.

## 6. Security-level comparison

Report three independent statements:

1. `paper_claimed_level`: the paper's claimed bit/security category and model.
2. `reproduced_estimate`: estimator version, attack model, parameters, and reproduced cost.
3. `proof_support`: whether the formal theorem that links the construction to its assumption is verified, conditional, failed, or unresolved.

Matching estimator numbers support parameter consistency, not theorem correctness. A proof flaw does not automatically lower the concrete bit estimate, and a matching bit estimate does not repair a proof flaw.

## 7. Reader-facing decision ladder

Answer only the strongest statement supported by evidence:

1. Is a paper proof claim invalid or unsupported?
2. Is the algorithm specification undefined or inconsistent on a reachable input?
3. Does a real implementation contain the same behavior?
4. Can an attacker trigger an observable effect?
5. Is confidentiality, integrity, authentication, key recovery, or availability actually broken?

If the evidence stops at step 1 or 2, say so plainly. Do not collapse the ladder into “secure/insecure.”

## 8. Required finding record

Every material finding should contain:

- location;
- source claim;
- exact finding;
- formal or empirical evidence;
- evidence type;
- affected layer;
- issue class;
- exploitability;
- practical impact;
- repair or next proof obligation;
- confidence and limitations.

Use a short verdict first, then the evidence table, then technical derivations.

Write the verdict in the user's language. Define game hop, unit group, terminal advantage, reduction loss, and similar specialist terms on first use. Keep the exact formal notation in the technical derivation.
