# Assessment Scope and Coverage Gates

## 1. Lattice algorithm design security

Minimum coverage:

1. Reconstruct all public algorithms, lattice relations, distributions, bounds, retries/failures and encodings.
2. Identify every in-scope parameter set and its exact LWE/RLWE/MLWE/SIS/MSIS/NTRU-style assumptions.
3. Build `lattice_decomposition.md` and `attack_surface.md` linking mathematical quantities to source variables.
4. Reproduce parameter-strength claims with at least one **executed public external** lattice estimator/analysis tool, with pinned version/commit and exact inputs. A self-written estimator may only cross-check the external result.
5. Check randomness, seed/nonce derivation and domain separation.
6. Check canonicality, malformed-input behavior, correctness and explicit failure events.
7. Apply `lattice-signature-checklist.md` for signatures or the lattice KEM/PKE checklist otherwise.

For a lattice **signature** algorithm, design coverage cannot be `COMPLETE` until these three priority tracks are recorded in `priority_tracks` for every parameter set:

- `KEY_FORGERY`
- `SIGNATURE_FORGERY`
- `SECURITY_STRENGTH`

Each track needs a state (`COMPLETE` or justified `NOT_APPLICABLE`), a bilingual conclusion, and evidence files. `NOT_APPLICABLE` is not valid for `SECURITY_STRENGTH` and is normally not valid for key/signature forgery on a signature scheme.

## 2. Formal-proof security

Minimum coverage when a proof/security theorem is claimed:

1. Extract exact target security property and theorem statement.
2. Build reduction/game graph and list assumptions/preconditions.
3. Audit game transitions, oracle simulation/programming, abort/failure terms, advantage composition and parameter constraints.
4. Select an appropriate verifier/prover for critical obligations.
5. Execute at least one source-derived critical proof obligation in an appropriate formal verifier when a theorem/reduction is claimed. If the selected prepared tool is missing, mark it blocked and request separate preparation. A smoke test or manual proof audit does not satisfy this gate.
6. Record all admitted, axiomatized, skipped, unknown or failed goals.

Every recorded proof finding must include a formal/checking reproduction bundle.

If no formal proof claim exists, document that fact and assess consistency of the claimed security model; do not invent a theorem.

## 3. Implementation security

Minimum coverage for C/C++ lattice implementations:

1. Build at least one reference parameter set.
2. Reproduce supplied KAT/unit tests.
3. Run compiler warnings **and an actual static-analysis tool** on keygen/sign/verify, samplers, pack/unpack and arithmetic; record a missing analyzer as blocked.
4. Run ASan/UBSan where supported and a dynamic-analysis tool such as Valgrind when compatible; record missing tools as blocked.
5. Fuzz public-key/signature parsing and verification with AFL++ or libFuzzer; record an unavailable fuzzer as blocked; include malformed/non-canonical boundary values.
6. Audit RNG/seed/nonce handling and secret lifecycle.
7. Assess secret-dependent branches/memory access and rejection timing; measure when practical.
8. Compare reference and optimized implementations for verification behavior.

Every recorded code finding must include a local reproduction harness or deterministic checker.

## 4. Reproduction gate

A finding cannot appear in a final report unless its `reproduction` object contains:

- at least one complete source file;
- `entry_file` matching one of those files;
- exact `command`;
- `working_directory`;
- bilingual `expected_result`;
- bilingual `actual_result` from an executed run, or an explicit environment-blocked result in non-final mode;
- evidence files/logs;
- reproduction scope and limitations.

Final mode does not accept placeholder pseudocode, `TODO`, or an unexecuted reproduction.

## 5. Completion and risk rating

Coverage states are `NOT_STARTED`, `PARTIAL`, `COMPLETE`. A dimension cannot be `COMPLETE` while any required tool-execution capability is `BLOCKED`, `NOT_RUN`, or supported only by manual analysis.

Use `PENDING` while any required gate is incomplete. Once complete, use `Severe`, `High`, `Medium`, or `Low`. A completed dimension with no confirmed security-impacting finding is `Low`.
