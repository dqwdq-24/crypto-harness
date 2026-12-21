# Proof obligations for hash-based signatures

Transcribe the **named theorem/lemma and its actual edition**, page/section, security notion, game definition, parameter restrictions, primitive assumptions, random-oracle or quantum-random-oracle access, adversarial signing/hash-query counts, success bound and reduction resources. Do not assert that XMSS, LMS/HSS, SPHINCS+ and SLH-DSA share a single proof, or that a standard automatically proves its implementations. If a paper treats SPHINCS+ but the target implements SLH-DSA, document construction and interface differences and establish theorem applicability rather than silently transferring a bound. A proof concern does not by itself establish an exploitable forgery.

Construct a scheme-specific reduction graph:

```text
source-defined EUF-CMA (or other stated game) under target public key
 -> exact signing-oracle transcript / fresh-message restriction
 -> forgery verification: input encoding -> OTS/FORS leaf(s)
    -> ordered Merkle path(s) -> expected public root
 -> case split on reused one-time/few-time material, distinct leaves,
    collisions/second preimages, PRF/chain failures and random-oracle bad events
 -> named primitive games with explicit query/time/memory/reduction loss
```

For **XMSS/LMS/HSS**, define stateful signing in the game (which index is consumed, whether repeated signing messages can reuse an index, and how rollback/clones/crash/concurrent calls are modeled). State the maximum leaf/subtree capacity, exhaustion behavior and whether state integrity is a *premise*, an operational recommendation, or established by the implementation. A stateless EUF-CMA theorem cannot justify a broken stateful state machine. For **SPHINCS+/SLH-DSA**, account for how the specified randomizer and digest map messages to FORS indices and hypertree leaves; include repeated-index probability/bounds and signature/query limits from the *actual* theorem, not an assumed birthday estimate. Check whether a stronger result such as strong unforgeability is claimed or needed.

Specify preconditions and loss for each primitive: one-wayness/second-preimage or collision resistance as actually invoked, pseudorandomness of seed derivation, tweakable hash properties with address and public seed, WOTS+/LM-OTS chain assumptions, FORS few-time properties, tree-path collision behavior, randomizer generation and domain-separated hashes. Keep classical/QROM assumptions separate; a classical random-oracle game does not automatically lift to quantum access. Represent the bound symbolically with source-defined terms, for example `Adv_forge <= loss_OTS + loss_tree + loss_PRF + loss_bad` **only as an audit skeleton, not a quoted theorem**; fill in actual coefficients, directions, query terms and conditions before asserting a number.

Source-specific independently checkable obligations may include injectivity of every serialized address tuple and domain type, deterministic reconstruction of the verification root from an accepted signature, correct WOTS+/LM-OTS digit and checksum lengths, FORS index extraction/path verification, uniqueness and monotonicity of persisted state, and consistency of randomizer/message/context handling. Pin checker/tool/version and retain exact executable model, assumptions, command and outputs. A bounded model or toy tree only proves that bounded statement; independent verification with the untouched target verifier is needed for an attack claim. Treat a theorem-premise counterexample as a **proof gap** until the original game and target version yield an independently confirmed exploit.
