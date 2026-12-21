# HQC attack objectives / 攻击清单

## A. KEY_RECOVERY / 目标公钥的解封装能力

For every hypothesis identify observed public `(h,s)` and exact transcript/query access. Derive the **source-specific** QC syndrome relation and weights; analyze applicable information-set decoding (ISD), dual / statistical attacks, hybrid guesses, QC cyclic structure, rank/weak-key subsets, equivalent keys and seed reuse. For leakage paths test decapsulation timing/failure or secret-dependent branches under explicitly stated oracle access. Distinguish recovery of a secret vector, any equivalent decapsulator, a challenge shared secret, and a key for an attacker-owned public key. Test original parameters where feasible; toy tests only demonstrate structure and require a separate full-parameter cost estimate. Confirm the target public relation with an untouched independent implementation where possible.

## B. CIPHERTEXT_FORGERY / IND-CCA 与失效路径

A chosen public-key encapsulation that produces a valid ciphertext is **expected behavior, not a break**. A genuine IND-CCA finding must supply a valid adversary game (challenge bit/secret, allowed decapsulation queries **excluding the challenge ciphertext**, success advantage and query count) or a concrete violation of the specified KEM correctness/failure target. Check:

- malicious modifications and canonicality of `u,v`, lengths, unused bits, equivalent encodings, hash/transcript omissions and shared-secret derivation;
- re-encryption equality, implicit rejection pseudorandom fallback and indistinguishable valid/invalid timing/errors;
- chosen-ciphertext reaction/decoding-failure, decoder boundary and repeated-query leakage, including adaptive oracle feasibility;
- fault injection, RNG reuse, weak ephemeral weight generation and optimized/reference parser or decoder disagreement;
- correctness DFR on exact parameter/noise distribution, rare failure confidence intervals, adversarial vs honest ciphertext distinctions.

Record whether a path yields a distinguisher, plaintext recovery, target shared-secret recovery, target long-term key recovery, or merely malformed-input rejection. Keep oracle restrictions and costs explicit. A different response to invalid ciphertext alone does not establish IND-CCA unless the chosen game and exploit are demonstrated.

## C. SECURITY_STRENGTH / 具体安全强度

For each original parameter set inventory families and state **applicable, excluded with source-backed reason, or untested**:

1. Primal and dual ISD, generalized birthday/nearest-neighbor variants, hybrid/representation variants applicable to source-defined weights and code rate.
2. QC/compact-key structural attacks, cyclic shifts, collisions, key/ephemeral vector search and weak-key mass; assess multi-target implications and public key count.
3. Attack on PKE message/noise/codeword, ciphertext confidentiality and decoding, separately from long-term key recovery.
4. Hash/preimage/collision and transform-bound contributions with actual output bits, domain separators, query limits and quantum algorithm assumptions.
5. Honest DFR and chosen-ciphertext failure-oracle amplification where observable; relate any proof loss to actual query budget.

Log optimized classical and quantum work, memory, success probability and costs **with units**; do not compare gate counts and bit operations as if interchangeable. Report minimum *comparable* cost across applicable attacks and claimed security level, with uncertainty and untested families. An independent estimator run is required for completed security coverage; a source-author estimator may corroborate but not independently confirm itself.

## D. Proof and code

Trace theorem -> game hops -> QCSD assumption / KEM transform -> decapsulation failure and random-oracle bound; formally execute a scheme-specific premise if proof claimed. Code paths: fixed-weight sampling, ring multiplication, code decoder, syndrome/ciphertext parser, re-encryption compare, rejection key and secret handling; build/KAT, static, sanitizers, dynamic, three fuzz campaigns and (when feasible) fixed-vs-random timing and differential reference/optimized behavior. Always connect an implementation observation to a reachable security property.
