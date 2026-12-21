---
name: crypto-paper-formal-verifier
description: This skill should be used when the user asks to "formally verify a cryptographic paper", "find the proof error", decide whether a counterexample shows a real vulnerability, or reproduce a claimed security level. It separates proof flaws, algorithm defects, exploits, and estimates using source-hashed tool evidence.
---

# Crypto Paper Formal Verifier

## Goal

Turn a cryptographic paper into a traceable, executable formal-security case study. Preserve the paper's actual construction and claims, reconstruct missing proof structure only when logically justified, select the smallest set of formal tools that can express the target security properties, run those tools when available, and convert the verified result into a reusable writing module for a paper, review, or technical report.

## Core rules

1. Ground every algorithm step, theorem, assumption, and parameter in the supplied paper or explicitly label it as reconstruction, inference, external knowledge, or added modeling choice.
2. Never silently repair a paper. If a definition, pseudocode step, theorem condition, reduction, or proof obligation is incomplete or inconsistent, preserve the original and record the issue separately.
3. Never report a property as machine-verified unless a formal tool actually ran successfully and the corresponding proof obligation has no remaining admitted, axiomatized, skipped, unknown, or failed goals beyond the explicitly declared assumptions.
4. Treat hardness assumptions as assumptions unless the formal development proves a reduction from another stated problem. A successful proof under DNTRU, RLWE, CDH, LWE, etc. does not prove the assumption itself.
5. Treat concrete estimators, attack-cost scripts, parameter searches, and experiments as evidence about concrete security, not as formal proofs.
6. Keep classical ROM, QROM, computational, symbolic, algebraic, and implementation-correctness claims separate. Do not use a symbolic proof to claim computational or QROM security.
7. Preserve exact distributions, randomness dependencies, oracle interfaces, rejection behavior, failure events, and adversarial capabilities. These are often the source of invalid reductions.
8. Use the paper's notation in the human-facing report. Introduce normalized internal names only in a mapping table.
9. Prefer one primary verifier plus the minimum auxiliary prover needed for missing mathematics. Do not translate into every supported tool by default.
10. Repeat verification after every material model or proof change. Keep all tool versions, commands, logs, and result hashes or timestamps needed to reproduce the run.
11. Keep proof status, affected layer, and exploitability as independent judgments. A failed lemma proves neither that the complete construction is insecure nor that deployed code is exploitable.
12. State the exact scope of every counterexample. Name the proposition it refutes, the source claim it represents, the dependent claims it blocks, and the broader claims it does not establish.

## Required workflow

### 0. Intake and source map

Read the full source material before proving anything. Include appendices, algorithm boxes, pseudocode, security definitions, lemmas, theorems, proof sketches, parameter tables, and footnotes that affect security.

For a long paper, first build a source map containing:
- construction/scheme names;
- algorithm locations;
- notation and algebraic domains;
- security definitions;
- hard-problem definitions;
- correctness lemmas;
- security theorems;
- proof sections and omitted-proof statements;
- parameter sets and claimed security levels;
- implementation-only details that may alter semantics.

When the host provides file-reading tools, use them rather than guessing from partial snippets. Inspect page images when equations, algorithm boxes, or diagrams are not faithfully extracted as text.

### 1. Reconstruct the complete algorithm or protocol

Create `algorithm_spec.md` before formalization.

For each algorithm or role, record:
- inputs, outputs, public parameters, secret state, and persistent state;
- sampling distributions and independence requirements;
- all deterministic computations;
- branch conditions, rejection paths, retry loops, and failure symbols;
- encodings/decodings and domain conversions;
- oracle or hash calls and their modeled domains/ranges;
- exact equations used by correctness or security proofs;
- communication messages and role transitions for interactive protocols.

Audit totality before algebraic correctness. Every inverse, division, decode, cast, and index must be defined before use for all accepted inputs. Check zero, non-unit, malformed, rejection, retry, and failure-symbol branches explicitly. A branch-order defect is an algorithm-spec finding until real implementation behavior is inspected.

Reconcile prose and pseudocode by source location. If they conflict, keep both readings, mark `SOURCE_CONFLICT`, and do not choose one silently.

Normalize the construction into executable pseudocode only after preserving the source-faithful form. See `references/formalization-patterns.md`.

### 2. Extract the security model

Create `security_model.md` with:
- target property: correctness, secrecy, IND-CPA, OW-CPA, IND-CCA, EUF-CMA, SUF-CMA, AKE, authentication, forward secrecy, unlinkability, etc.;
- computational or symbolic model;
- classical ROM, standard model, QROM, or another oracle model;
- adversary input, adaptive choices, corruptions, oracles, and query limits;
- challenge generation and win condition;
- advantage definition and negligible terms;
- decryption/signature failure events and how they enter the bound;
- every hardness or idealization assumption.

If the paper claims a final property but only proves an intermediate property, record the gap explicitly.

### 3. Build and audit the reduction graph

Create `reduction_graph.md`. Represent the proof as a directed graph:

`target theorem -> games/hybrids -> reductions -> assumptions/lemmas -> external theorems`.

For every game hop or reduction, record:
- exact distributions before and after;
- distinguisher/reduction input and output;
- what secret information the reduction knows or does not know;
- oracle simulation method;
- abort/failure events;
- success-probability transformation;
- advantage loss;
- runtime/query loss;
- whether the reduction is tight, loose, heuristic, or omitted.

Require `G0` to match the real algorithm. A modified or ideal game may differ only through an explicit equality, reduction, or statistical-distance bound. Do not describe an intermediate-game modification as an algorithm change, and do not use a silent repair of source pseudocode as the real game.

Check direction carefully: to show problem X is at least as hard as Y, an efficient solver for X must yield an efficient solver for Y. Flag reversed arrows.

Check probability language carefully. Distinguish:
- non-negligible advantage;
- success probability noticeably above guessing;
- overwhelming success;
- statistical distance;
- perfect equality of distributions.

Do not accept a theorem stated for overwhelming-success solvers as a proof for arbitrary non-negligible-advantage solvers unless an amplification argument is formalized.

Keep the terminal-game advantage in the composed bound until exact zero or a concrete/statistical bound is proved. A negligible term is not zero. Audit the carrier set of every replaced distribution, especially additive rings versus multiplicative unit groups and distributions conditioned on invertibility.

### 4. Select formal tools

Read `references/tool-selection.md` and run `scripts/check_formal_tools.py --smoke` when code execution is available. Pass `--root` or set `FORMAL_TOOLS_ROOT` for a nonstandard deployment. Do not rely on an interactive-shell PATH.

Choose tools by proof obligation, not by popularity:
- EasyCrypt: classical computational game-hopping, IND/OW/EUF reductions, probability programs.
- CryptoVerif: computational protocol proofs and automated game transformations when its algebraic model fits.
- ProVerif or Tamarin: symbolic protocol secrecy/authentication/replay/state reasoning; never use them alone to claim computational lattice or QROM security.
- Isabelle/HOL with qRHL-tool: quantum programs, QROM/post-quantum relational reasoning, or when a theorem-prover foundation is required for the final quantum claim.
- Rocq with SSProve: modular probabilistic cryptography and detailed mathematical lemmas when algebra/distribution reasoning is the bottleneck.

For mixed proofs, split obligations. Example: EasyCrypt for a classical PKE reduction, Isabelle/qRHL for a QROM transform, and Rocq/SSProve for a difficult distribution lemma.

Interpret the inventory fields separately: `installed` means an executable was found, `runnable` means its probe succeeded, and `configured` means a bundled capability test passed. If a required tool is absent or fails its capability test, record an environment limitation and mark the obligation `UNRUN`. Do not fabricate tool output.

### 5. Create the formalization plan

Create `formalization_plan.md` before writing verifier code. For every theorem, list:
- formal target statement;
- source theorem/definition;
- selected tool;
- abstract assumptions/interfaces;
- concrete definitions to encode;
- lemmas needed;
- expected proof strategy;
- acceptance criterion.

Separate two levels:

**Level A: structural cryptographic proof.** Model rings/groups and hard problems through precise interfaces/assumptions and verify the reduction/game logic.

**Level B: mathematical discharge.** Replace selected abstract assumptions with proved algebraic, probabilistic, distributional, or number-theoretic lemmas where practical.

Do not hide Level B obligations inside informal comments.

### 6. Translate into formal language

Place generated verifier sources under `formal/<tool>/`.

Follow the paper exactly first. Introduce helper abstractions only with a mapping back to the source notation.

At minimum formalize:
- types/domains;
- random samplers;
- scheme algorithms or protocol roles;
- security experiment;
- hard-problem experiment(s);
- reduction/adversary wrapper;
- game sequence or invariant;
- probability/advantage statement;
- correctness/failure condition when used by the security theorem.

Use `references/formalization-patterns.md` for tool-specific modeling patterns. When exact syntax depends on tool version, inspect the installed tool's examples or official documentation before generating code.

### 7. Execute the verifier

When the selected tool is installed, actually run it. Capture:
- tool name and version;
- exact command;
- working directory;
- source files;
- exit code;
- stdout/stderr;
- elapsed time;
- proof status and remaining obligations.

Store exact argv, case-relative working directory, exit code, ISO start time, elapsed seconds, tool version, environment identifier, result summary, and remaining goals in the obligation's `run` object. Run `scripts/hash_case_artifacts.py` to refresh source, formal-file, and log hashes.

Save logs under `logs/`.

A parser/type-check success is not a security proof. Require completion of the intended theorem/query.

### 8. Interpret tool output

Classify each formal target using exactly one of these statuses. Keep `paper_claim`, `formal_target`, and `finding` separate; status always applies to `formal_target`:
- `VERIFIED`: target theorem/query machine-checked with only declared assumptions.
- `VERIFIED_CONDITIONAL`: machine-checked, but depends on additional explicit axioms, imported theorem hypotheses, or modeling assumptions not proved here.
- `FAILED`: tool found a counterexample/attack or the proof goal is refuted under the current model.
- `UNKNOWN`: verifier cannot conclude, times out, or leaves unresolved proof obligations.
- `UNRUN`: source generated or planned but required tool was not executed.
- `PAPER_GAP`: the source paper lacks information needed to state or justify the target theorem.
- `MODEL_MISMATCH`: the selected formal model cannot support the paper's claimed security interpretation.

For symbolic tools, report attack traces and reachable states. For interactive theorem provers, report remaining goals/admitted axioms. For game-based tools, report the final advantage relation and assumptions. Never reduce all outputs to a binary pass/fail.

Then read `references/issue-classification.md` and classify each material finding independently by:
- `affected_layer`: `PROOF`, `ALGORITHM_SPEC`, `CONSTRUCTION`, `IMPLEMENTATION`, `PARAMETERS`, or `EXTERNAL_THEOREM`;
- `issue_class`: the concrete failure mode;
- `evidence_type`: formal proof, counterexample, symbolic trace, exact computation, executable test, estimator, source audit, manual analysis, or not run;
- `exploitability`: `NOT_APPLICABLE`, `NOT_ESTABLISHED`, `PLAUSIBLE`, or `DEMONSTRATED`;
- practical impact and repair/next obligation.

A `FAILED` status describes the formal obligation. It does not determine these fields automatically. For example, a Rocq counterexample to a unit-group distribution lemma establishes a proof flaw only unless the counterexample is also mapped to a reachable execution and security break.

### 9. Iterate and cross-check

After any non-`VERIFIED` result:
1. Classify the cause: extraction error, syntax/type error, modeling mismatch, missing assumption, missing lemma, invalid reduction, unsupported theory, counterexample, timeout/resource issue, or source ambiguity.
2. Compare the formal model against `algorithm_spec.md` and `security_model.md` before changing the proof.
3. Fix translation/modeling errors without strengthening the theorem silently.
4. If a stronger assumption is required, add it explicitly and downgrade to `VERIFIED_CONDITIONAL`.
5. Re-run the verifier and archive the new log.
6. When practical, validate a critical claim through an independent path: a second prover, a small executable model, an algebraic sanity check, or a manually reconstructed probability bound.
7. Stop only when the result is stable or the unresolved limitation is precisely stated.

Use `scripts/audit_manifest.py --mode migration` only for legacy manifests. Before publishing any conclusion, set schema version 3 and `analysis_state: FINAL`, then require `scripts/audit_manifest.py --mode final` to pass.

### 10. Produce the final analysis and writing module

Read `references/output-schema.md` and create these outputs when the task scope supports them:

- `algorithm_spec.md`
- `security_model.md`
- `reduction_graph.md`
- `formalization_plan.md`
- `formal/` verifier sources
- `logs/` verifier outputs
- `verification_manifest.json`
- `security_verification_report.md`
- `paper_security_section.md`

Lead with a reader verdict that answers, in order:
1. whether a paper claim is invalid or unsupported;
2. whether the algorithm specification is partial or inconsistent;
3. whether the same behavior is confirmed in an implementation;
4. whether attacker-triggered impact or an exploit is demonstrated;
5. whether the claimed concrete security level was reproduced and what that estimate does not prove.

Then provide a compact findings table with location, finding, evidence, affected layer, exploitability, practical impact, and repair. The detailed report must distinguish:
1. what the paper explicitly claims;
2. what was reconstructed from the paper;
3. what was machine-verified;
4. what remains an assumption;
5. what failed or remains unresolved;
6. whether concrete parameters are supported only by estimators/heuristics.

Do not answer “the paper is insecure” when the established result is only “the published proof is invalid.” State both the confirmed finding and the assurance boundary in plain language.

Write the reader verdict in the user's language. Define specialist terms at first use, then preserve precise mathematical terminology in technical sections.

The writing module `paper_security_section.md` must convert the verified result into publication-ready prose without overstating assurance. Preserve the source paper's terminology and target venue style when known. Do not write "formally verified" for `UNRUN`, `UNKNOWN`, `PAPER_GAP`, or `MODEL_MISMATCH` results.

## Stopping conditions

Do not continue claiming end-to-end security when any of the following applies:
- a critical algorithm step is missing from the paper;
- an accepted algorithm input reaches an undefined operation or unspecified branch;
- a security definition cannot be reconstructed unambiguously;
- the chosen verifier cannot express the target model;
- a proof requires an undeclared stronger assumption;
- a tool reports a valid attack/counterexample;
- a final QROM claim is supported only by a classical or symbolic model;
- tool execution was not performed.

Instead, report the strongest verified prefix of the argument and the exact next obligation.

## Bundled resources

- `references/tool-selection.md`: decision table for verifier selection and multi-tool decomposition.
- `references/formalization-patterns.md`: source-to-formal-model mapping rules and common proof patterns.
- `references/issue-classification.md`: proof-versus-algorithm-versus-implementation taxonomy, counterexample scope, and reader verdict rules.
- `references/output-schema.md`: required report and manifest structure.
- `references/verification-manifest.schema.json`: machine-readable schema v3 structure.
- `references/quality-gates.md`: completeness checks before calling a result verified.
- `scripts/check_formal_tools.py`: detect locally available verifier executables.
- `scripts/tool_registry.py`: canonical tool IDs and version probes.
- `scripts/init_case.py`: create a reproducible case workspace.
- `scripts/audit_manifest.py`: reject unsupported verification-status claims.
- `scripts/hash_case_artifacts.py`: refresh source, formal-source, and log hashes.
- `scripts/migrate_manifest.py`: create an explicitly unfinished schema-v3 draft from a legacy manifest.
- `examples/smoke/`: bounded capability checks used by tool discovery.
- `tests/`: negative and regression tests for discovery and manifest auditing.
