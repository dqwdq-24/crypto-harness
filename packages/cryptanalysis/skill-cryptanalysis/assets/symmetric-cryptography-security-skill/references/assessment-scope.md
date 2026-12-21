# Scope and status rules

## Intake minimum

Record the source/specification hash, implementation language and build system, primitive and parameter set, mode/AEAD name, key and tag sizes, round count, nonce/IV and counter rules, claimed security notion, expected API behavior, and authorized test boundary. Preserve the original package before unpacking or patching.

## Coverage dimensions

| Dimension | Required evidence | Allowed conclusion |
|---|---|---|
| Primitive design | source-derived parameters plus a pinned cryptanalytic result or a precise literature comparison | strength/attack claim only for the stated parameters |
| Mode/composition | equations, misuse tests, vectors, and oracle behavior | mode or composition impact; do not blame the primitive without evidence |
| Implementation | real code path under sanitizer/fuzzer/constant-time or differential test | implementation finding for the tested build/configuration |
| Deployment | captured configuration, library/provider version, limits and key lifecycle | scoped operational finding |

## Status vocabulary

- `EXECUTED`: command ran in the assessment container and evidence is complete.
- `THEORETICAL`: reasoned from a specification or proof; no executable confirmation.
- `PLAUSIBLE`: a concrete hypothesis with partial evidence; prerequisite remains.
- `NOT_ESTABLISHED`: attempted and not confirmed, or evidence is insufficient.
- `BLOCKED`: required source, tool, permission, or environment was unavailable.
- `PENDING`: dimension or overall rating cannot be finalized yet.

Reduced-round, reduced-key, toy-message, or simulated attacks are `THEORETICAL`/`EXECUTED` structural demonstrations only. They cannot be called a full break unless the exact claimed parameter set and threat model are exercised.

## Severity guidance

`Severe` means practical key recovery, universal forgery, plaintext recovery, or catastrophic nonce/mode failure under ordinary stated use. `High` means a reliable attack requiring a realistic but non-default condition, or a broad implementation flaw exposing confidentiality/integrity. `Medium` means a constrained but material reduction, misuse path, or exploitable boundary. `Low` means defense-in-depth, narrow precondition, documentation gap, or a minor leak with no demonstrated security compromise. Explain the preconditions and affected users rather than assigning severity from the algorithm name.
