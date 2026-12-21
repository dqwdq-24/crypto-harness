# Formal Tool Selection

## Decision table

| Proof obligation | Primary choice | Good auxiliary choice | Do not claim from this alone |
|---|---|---|---|
| Classical IND-CPA/OW-CPA/EUF-CMA game hopping and reductions | EasyCrypt | Rocq/SSProve | QROM security |
| Classical computational protocol proof with automated game transforms | CryptoVerif | EasyCrypt | Algebra not supported by the model |
| Symbolic secrecy, authentication, replay, compromise, state | Tamarin or ProVerif | the other symbolic tool | Computational lattice hardness or QROM security |
| QROM, quantum adversaries, post-quantum relational reasoning | Isabelle/HOL + qRHL-tool | EasyCrypt for classical subproofs | A full proof if the qRHL/QROM obligations remain imported or unproved |
| Detailed probabilistic, algebraic, distribution, or modular cryptography lemmas | Rocq + SSProve | Isabelle/HOL | End-to-end protocol security unless linked to the security game |
| Implementation correctness | Use an implementation-verification stack suited to the language | Link to the cryptographic proof through a refinement theorem | Cryptographic security from memory-safety alone |

## Selection procedure

1. Identify the exact final theorem and adversary model.
2. Determine whether the final claim is classical computational, symbolic, or quantum/QROM.
3. Choose one primary tool capable of expressing that final claim.
4. Split difficult mathematical lemmas into an auxiliary theorem prover only when needed.
5. Keep a theorem-to-tool map in `formalization_plan.md`.
6. If a tool cannot express a required assumption or oracle behavior faithfully, mark `MODEL_MISMATCH` and select another tool.

## Recommended decomposition patterns

### Classical PKE/KEM in the standard model or classical ROM

Use EasyCrypt for:
- real security game;
- hybrid games;
- reduction adversaries;
- advantage accounting;
- correctness/failure terms needed by the theorem.

Use Rocq/SSProve only if a distribution or algebraic lemma is too cumbersome in EasyCrypt.

### QROM KEM from a classical PKE

Use:
- EasyCrypt for the classical PKE reduction if useful;
- Isabelle/HOL + qRHL-tool for the QROM transform or quantum-adversary theorem;
- a formal interface theorem linking the PKE property proved classically to the premise consumed by the QROM theorem.

Do not merely cite an informal FO theorem and call the final KEM machine-verified.

### Interactive protocol using standard cryptographic primitives

Use Tamarin or ProVerif for:
- message flow;
- state transitions;
- authentication;
- secrecy;
- replay and compromise scenarios.

If the paper's contribution is the computational proof of a custom primitive, verify that primitive separately with EasyCrypt/CryptoVerif/qRHL and make the symbolic abstraction explicit.

## Tool availability

Run `scripts/check_formal_tools.py --smoke` before promising execution. Supply `--root` or `FORMAL_TOOLS_ROOT` when tools live outside PATH. Interpret `installed`, `runnable`, and `configured` separately. If the chosen tool is missing or its capability check fails:
- generate the model and exact run instructions when feasible;
- mark the result `UNRUN`;
- list the missing executable/library;
- never invent output.

Record canonical tool IDs from `scripts/tool_registry.py`. Also inventory SageMath, Python, Git, Maude, SMT backends, and estimator repository commits when they contribute evidence.

## Result interpretation reminders

- Parser/type-check success is not theorem success.
- A Tamarin lemma marked verified is valid in its symbolic model, not automatically in the computational model.
- ProVerif may over-approximate; an inability to prove is not automatically an attack.
- An imported axiom or admitted lemma makes the enclosing theorem conditional.
- A concrete-security estimator is not a formal verifier.
- A theorem-prover counterexample refutes the encoded proposition; it is not automatically a construction attack or implementation exploit.
- To claim an implementation vulnerability, connect the formal finding to inspected executable code, attacker-controlled input, and observable impact.
