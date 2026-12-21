# Lattice Signature Security Checklist

Use this checklist after reconstructing the exact construction. It is a set of verification obligations, not automatic findings.

## 1. Construction map

Record for every parameter set:

- lattice problem: LWE/RLWE/MLWE/SIS/MSIS/NTRU/other;
- ring/module dimension, modulus, ranks and decomposition dimensions;
- secret/error/mask distributions and support;
- public-key equation;
- signing equation;
- verification equation;
- challenge distribution and entropy;
- norm, rejection, hint and packing bounds;
- hashes/XOFs and domain-separation strings/tags;
- seed/nonce/randomness derivation;
- exact claimed security notion and model.

## 2. Key-forgery / equivalent-key track

Check:

1. Can the public-key relation be inverted more cheaply than claimed through primal, dual, hybrid, decoding or NTRU-specific attacks?
2. Is there an equivalent short secret/trapdoor that signs successfully even when it is not the generated secret key?
3. Do weak/degenerate public keys or rank-deficient instances exist, and can an attacker choose or induce them?
4. Is public-key parsing canonical and does key registration bind exactly one byte representation to one mathematical key?
5. Can nonce/mask/seed reuse expose linear relations sufficient for secret recovery?
6. Do signing retries, rejection counts, timing, cache behavior or faults leak information usable for secret recovery?
7. Do optimized implementations change arithmetic ranges or key equations?

For any positive signal, build a local key-recovery/equivalent-key harness. For infeasible full attacks, include a reduced structural reproducer plus a full-parameter estimator reproduction.

## 3. Signature-forgery track

Check:

1. Map verifier acceptance to an explicit system of lattice/norm/hash constraints.
2. Evaluate direct SIS/MSIS or short-vector forgery against the actual acceptance bounds.
3. Verify challenge entropy, distribution and collision/grinding resistance.
4. Verify all transcript fields are hashed and domain-separated.
5. Test non-canonical encodings, alternate representations and parser differentials for SUF-CMA relevance.
6. Test norm/range checks for omission, integer overflow, signedness and reduction mismatches.
7. Test hints/decomposition/rounding consistency.
8. Test malformed signatures and boundary values against all implementations.
9. Check whether randomness reuse first yields key recovery and then a fresh forgery.
10. Distinguish existential forgery, strong forgery, replay and mere malformed-input acceptance.

A real forgery reproducer must generate a message/signature pair that the target verifier accepts and must document freshness and oracle history relevant to the claimed security notion.

## 4. Concrete security-strength track

For each parameter set evaluate all applicable attacks:

- primal lattice reduction;
- dual lattice reduction;
- hybrid/guessing variants;
- BKW/decoding variants when relevant;
- SIS/MSIS short-vector/forgery cost;
- NTRU-specific attacks when relevant;
- exhaustive search/challenge/hash security;
- classical and quantum interpretations;
- multi-target/query effects where applicable.

Record estimator version/commit, exact parameters, distribution model, cost model, memory, success probability and the minimum reproduced cost. Never report a single bit-security number without naming the attack that attains it.

## 5. Distribution and rejection checks

- Verify rejection sampling produces the intended target distribution.
- Test whether acceptance/rejection probability depends detectably on secret values.
- Audit bounded samplers, centered-binomial/Gaussian/uniform sampling and conversion code.
- Check nonce/mask uniqueness and PRF/XOF domain separation.
- Record abort/retry caps and failure probability.

## 6. Verification and encoding checks

- Verify public key, signature, challenge, hints and polynomial/vector encodings are canonical where required.
- Reject out-of-range coefficients and trailing/ambiguous encodings.
- Compare reference and optimized parser/verifier behavior on identical malformed corpora.
- Check arithmetic width, reductions and norm computations at boundaries.

## 7. Proof/model checks

- Match EUF-CMA/SUF-CMA claims to the actual verifier and encoding semantics.
- Identify every ROM/QROM programming/reprogramming step.
- Check reduction loss, abort probabilities and tightness assumptions.
- Check assumption parameters exactly match implementation parameters.
- Treat an unverified transform or lemma as a proof obligation, not as a demonstrated forgery.
