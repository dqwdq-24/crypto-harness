# Symmetric-cipher attack playbook

## How to interpret the objective

For a `k`-bit key, exhaustive search is the baseline of about `2^k` primitive evaluations for a unique key (adjust for multi-target, known plaintext, verification cost, and quantum assumptions). A successful attack may lower key-recovery work below that baseline, but a distinguisher, plaintext recovery, forgery, nonce-reuse break, timing leak, or fault attack can violate the stated security goal without recovering the key. State the exact game and success condition.

## Threat-model ladder

Use the weakest sufficient model and record the capability boundary:

`ciphertext-only -> known-plaintext -> chosen-plaintext -> chosen-ciphertext -> related-key -> physical access`

Remote timing, cache observations, protocol oracles, and fault access do not automatically fit this ladder; describe their channel and repeatability separately.

## Attack family matrix

| Family | Representative attacks | Required model | What to test and report |
|---|---|---|---|
| Generic search | brute force, time-memory tradeoff, meet-in-the-middle | ciphertext-only / known plaintext | key-space size, verification ambiguity, memory and time; double encryption MITM around `2^(k/2)` only when the construction permits it |
| Classical statistics | differential, linear | chosen / known plaintext | characteristic probability or linear bias, active S-boxes, data complexity, last-round subkey recovery |
| Statistical variants | truncated, impossible differential, boomerang, rectangle, multiple-linear, zero-correlation | chosen / known plaintext | distinguisher conditions, filtering probability, key-ranking and whether a full-parameter recovery follows |
| Algebraic/structural | algebraic, interpolation, Gröbner basis, XL, integral, higher-order differential | known / chosen plaintext | exact polynomial system or integral balance, degree, variables, solver cost, and reduced-round boundary |
| Round-structure | slide, biclique, invariant-subspace, MITM variants | known / chosen plaintext | self-similarity or meet boundary, memory/data costs, and any key-recovery advantage over search |
| Key relation | related-key, weak-key subsets | related-key | key-difference model, oracle control, affected parameter sets, and whether the result is theoretical only |
| Side channel | timing, cache, SPA, DPA, CPA, EMA | remote/local physical observation | leakage model, trace/sample count, statistical test, noise controls, key-byte success, and countermeasure coverage |
| Fault | DFA, fault injection, safe-error and instruction-skip variants | physical access | injection point/model, correct/faulty pairs, key equations, success rate, equipment and reproducibility |

The table is a taxonomy, not evidence. A paper or tool name does not prove that the supplied implementation is vulnerable.

## Primitive-specific routes

- **AES and SM4:** record exact key size and round count. Test differential, linear, integral, impossible differential, MITM, related-key, biclique, and algebraic routes where their assumptions match. Do not promote reduced-round or related-key results to ordinary full-round security.
- **ChaCha20 and other ARX designs:** record word size, rotation constants, round count, nonce/counter layout, and block limits. Test rotational/differential and related-nonce hypotheses, state recovery, reduced-round distinguishers, counter wrap, and stream truncation. Use ARX-specific models rather than S-box metrics.
- **Unrecognized primitives:** identify the construction family and select a recognized estimator/model. Do not reuse AES-specific numbers or labels.

## Mode and AEAD routes

- CBC/PKCS#7: padding oracle, IV manipulation, unauthenticated ciphertext, padding ambiguity, and distinguishable errors.
- CTR/stream modes: nonce/counter reuse, wraparound, truncation, reordering, and keystream recovery.
- GCM: nonce uniqueness, GHASH collision/root behavior, tag truncation, length encoding, invocation limits, and multi-user/query bounds.
- CCM/CBC-MAC: associated-data and length binding, nonce reuse, tag truncation, and verification ordering.
- ChaCha20-Poly1305: one-time Poly1305 key derivation, nonce reuse, counter limits, tag comparison, and AAD/length encoding.
- XTS: tweak uniqueness, sector-size limits, ciphertext stealing, key separation, and the absence of authentication.
- SIV/deterministic modes: deterministic leakage, synthetic-IV binding, replay semantics, and whether the implementation meets the claimed misuse bound.

## Automation and proof obligations

Use MILP/SAT/SageMath or CLAASP to search differential/linear/integral characteristics and algebraic constraints. Use TeSCaSE for authorized AES-side-channel datasets/CPA workflows, gem5 to model cache/hardware leakage when the supplied platform is represented, and crypto-condor for standards/KAT and API conformance. These tools produce evidence for their modeled question; they do not certify full-round security or constant-time behavior by installation alone.

For each route write:

`attacker capability -> observations/oracle -> equation or code path -> data/time/memory -> success criterion -> security impact -> missing prerequisite`

## Mode and implementation edge cases

Exercise zero and maximum lengths, malformed encodings, boundary tag/nonce lengths, repeated nonces, failed verification, concurrent state, rekeying, provider fallback, hardware/software dispatch, integer overflow, truncation, and parser differentials. Compare reference and optimized implementations on identical vectors. Constant-time measurements are evidence for the tested build and noise model, not a universal proof.
