# Code-based attack and construction checklist

Start with exact source equations and parameters. State whether the public problem is binary or nonbinary syndrome decoding, rank-syndrome decoding, code equivalence, a structured code distinguisher, or another assumption. Preserve the secret code family and any quasi-cyclic/quasi-dyadic structure.

## Signatures

- Reconstruct keygen, message/hash-to-syndrome, signing/decoding, retries, signature encoding, and verifier equation.
- Test target-public-key equivalent signer or secret-code recovery; distinguish it from generating a fresh attacker key.
- Test fresh-message EUF-CMA and, if claimed, fresh-signature SUF-CMA forgery against the unmodified verifier.
- Check low-weight codewords, code equivalence, distinguishers, shortened/punctured subcodes, key compression, repeated decoding or signing randomness, salt collisions, malformed encodings and domain separation.
- Estimate generic decoding and any construction-specific structural attack separately.

## KEM/PKE

- Reconstruct keygen, error sampling, encapsulation, decapsulation, CCA transform, validity checks and implicit rejection; identify decapsulation failure and leakage events.
- Assess IND-CCA2 under the actual decapsulation-query model. Run malformed-ciphertext and reaction tests on the supplied code when available.
- Estimate syndrome decoding/ISD, structural key recovery, low-weight/dual attacks, failure or reaction attacks, multi-target attacks, and scheme-specific combinatorial attacks as applicable.
- Preserve the distribution and number of solutions used by an estimator; do not substitute a generic random-code instance for a structured target without justification.

## KEX

- Identify authentication mechanism, shared-secret derivation and session identifiers. A KEM-only flow does not establish KEX authentication.
- Test the exact claimed CK/CK+/eCK/eCK-PFS freshness and corruption queries, unknown-key-share, key-compromise impersonation, replay and transcript binding as applicable.
- Assess long-term and ephemeral key reuse and forward secrecy in the claimed model.

## Concrete estimates

For each parameter set list every candidate attack with objective, applicability, source-derived inputs, attacker memory, number of targets and queries, classical/quantum model, bit cost and uncertainty. The primary generic decoder estimator is `cryptographic_estimators`; SageMath or a source-supplied independent script may support code-specific algebra or cross-checks. A tool's unsupported quantum path is `PENDING`, not a derived number. A lower cost among applicable families is the reported reproduced strength; distinguish a cost estimate from a demonstrated exploit.
