# Theoretical foundations for the assessment

Use these foundations to explain an attack, not as a substitute for running it.

## Probability and information theory

Shannon's entropy, conditional entropy, mutual information, and statistical independence describe how much an observation can reveal. Differential and linear cryptanalysis depend on probabilities, biases, and assumptions about independence; record the exact sampling assumptions and do not turn a distinguisher into a key-recovery claim without a reduction or experiment.

## Algebra and finite fields

AES and many S-box analyses use finite-field operations, especially `GF(2^8)`. AES MixColumns is a linear transformation over that field and the S-box is an inversion/affine construction. SM4 has its own nonlinear transformation and linear layers; do not copy AES equations to SM4. ARX designs such as ChaCha20 use modular addition, rotation, and XOR, so rotational and differential models are more appropriate than finite-field S-box metrics.

## Complexity and security strength

State whether a cost is primitive evaluations, bit operations, circuit gates, memory, traces, queries, or wall-clock time. Compare only like metrics. A classical exhaustive-search baseline near `2^k` and a quantum square-root search model are different claims; quantum estimates require an explicit oracle and resource model. Account for multi-target and verification costs.

## Proof and experiment boundary

A distinguisher, characteristic, solver result, timing correlation, or fault equation establishes only the modeled property. To claim a security risk, connect it to the supplied parameter set and security game, reproduce it against the real implementation when applicable, and state any remaining key-recovery, forgery, or deployment prerequisite.
