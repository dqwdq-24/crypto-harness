# Reproduction Patterns for Code-Based Findings

Use these patterns as structure only. Replace every placeholder with values and code derived from the supplied algorithm. Final validation rejects placeholder reproduction code.

## 1. Concrete security-strength finding

Preferred reproduction:

1. Export the exact parameter set from the specification/code into a small data object.
2. Pin estimator version/commit.
3. Execute every applicable attack variant separately.
4. Emit machine-readable results including attack name, cost metric, time, memory and success probability.
5. Select the minimum only after confirming metrics are comparable.

The report reproduction source should be a complete wrapper script, not just an estimator command copied from a paper.

## 2. Target-key recovery / equivalent-key finding

A faithful harness should:

1. generate or load the target key pair using the supplied reference implementation;
2. expose only observations allowed by the stated threat model;
3. run the candidate key-recovery/equivalent-key procedure;
4. use the recovered capability for a fresh signature or decapsulation, as appropriate;
5. verify the result against the original target public key and an independent checker;
6. print an unambiguous success/failure line and preserve exact inputs and outputs.

If full parameters are infeasible, split this into:

- a `REDUCED_INSTANCE` structural harness; and
- an `ESTIMATOR_REPRODUCTION` for the full parameter set.

Do not describe the reduced-instance success as a full key forgery.

## 3. Signature-forgery finding

A faithful harness should:

1. generate/load the target public key;
2. make only signing queries permitted by the claimed notion;
3. construct a candidate `(message, signature)` pair;
4. establish freshness relative to oracle queries;
5. call the scheme's own reference verifier;
6. print the verifier return value and save the exact forged input.

For SUF-CMA, distinguish a fresh signature on an already signed message from a simple byte-level re-encoding that the scheme declares equivalent.

## 4. KEM and KEX security findings

For KEM IND-CCA2, exercise the supplied decapsulator and preserve the challenge, allowed oracle queries, rejection behavior and adversary advantage; a malformed ciphertext accepted by one path is not by itself an IND-CCA2 break. For KEX, preserve full role transcripts, session matching, freshness/corruption queries and the claimed security game; a KEM-only local test cannot establish authenticated KEX or forward secrecy.

## 5. Canonicality/parser/verifier finding

Generate the exact malformed or alternate encoding and run it through all relevant reference/optimized verifiers. Preserve a corpus file and a small deterministic harness that prints each implementation's return value.

## 6. Rejection/timing leakage finding

The reproduction should generate controlled secret/input classes, collect timing/retry observations, run the selected statistical test, and save raw samples plus analysis output. Do not claim key recovery unless the leakage is actually converted into recovered secret information.

## 7. Formal-proof finding

Use one of:

- a minimal verifier file containing the failed obligation;
- a deterministic finite/exact counterexample search;
- a symbolic trace reproducing the violated premise;
- a checker that evaluates both sides of the claimed identity/bound on a source-derived instance.

The report must state exactly which source claim the reproduction represents and what broader claims remain unrefuted.

## 8. Code-safety finding

Prefer a minimal harness linked to the real affected code. Include build command, sanitizer/fuzzer flags, exact input, runtime command and raw log. Source-only static suspicion is not a demonstrated runtime exploit.
