---
name: hqc-security-assessment-skill
description: 面向 HQC（Hamming Quasi-Cyclic）码基后量子 KEM 的证据驱动安全评估：密钥恢复、IND-CCA 密文攻击、具体强度、解码失败、证明与实现；生成可重复的中英双语报告。
author: Anxiao Song
affiliation: CityU of Macau; Xidian University
created: 2026-10-05
creation_date: 2026-10-05
---

# HQC post-quantum security assessment / HQC 后量子安全评估

## Objective and boundary

Evaluate an **identified version of HQC KEM**, not an unspecified code-based scheme. Follow the lattice assessment skill's decomposition-first, attack-objective-driven, repeated-reproduction and bilingual-report discipline, **not** its lattice assumptions, signature forgery tracks or lattice estimator. An HQC KEM has no signature verifier: never label ciphertext validity as signature forgery or claim key recovery from a toy instance. Read `references/hqc-decomposition.md`, `references/attack-checklist.md`, `references/estimation-and-tools.md`, `references/evidence-and-stability.md`, `references/manifest-contract.md`, `references/report-mapping.md`, `references/proof-obligations.md`, and `references/sources.md` before a case.

The package's root `SKILL.md`, scripts and references are the portable source of truth. Hosts with file/shell access use the **same** package; provider adapters may change only invocation, not evidence gates. Run inside an active project: install skill project-locally; put cases at `<project>/.hqc/cases/` and managed tools at `<project>/.hqc/tools/`. Never default to home caches/system installation, apt, sudo, or API-only claims of execution. Honor explicit output paths only when supplied intentionally. All commands and inputs must stay within authorized supplied targets/local instances.

## Non-negotiable assessment rules

1. Inventory and hash the actual specification, variant/version, parameters, proof, implementation, build/test/KAT and estimator sources. Cite source anchors (page/section/line) for all source-derived claims; external references are background, not substitutes for the supplied source. If no target source is supplied, produce a reusable assessment plan, not a fabricated assessment.
2. Decompose HQC keygen/encaps/decaps **before** attack or estimator conclusions. Distinguish fixed-weight QC syndrome-decoding / codeword search, the concatenated error-correcting code, the KEM transform, rejection policy and exact parameter/version conventions. Write `source_map.md`, `hqc_decomposition.md`, `attack_surface.md`, `algorithm_spec.md`, `security_model.md` and a dependency graph. Do not silently conflate distinct HQC specification vintages.
3. For **every in-scope parameter set**, assess three priority tracks: `KEY_RECOVERY` (target public key's secret or an equivalent decapsulator), `CIPHERTEXT_FORGERY` (meaning a chosen-ciphertext attack on the claimed IND-CCA game, shared-secret distinguisher, decapsulation-oracle/failure/timing exploit; a syntactically valid ciphertext alone is not a break), and `SECURITY_STRENGTH` (classical/quantum concrete costs). Record tested hypothesis, adversary access, equation, success condition, negative/positive evidence and scope. A new attacker-owned key or a reduced-instance success is not a full-target break.
4. Design: check QC structure/rank and weak keys, decoding/dual/ISD and applicable structural attacks, errors and codeword distributions, message/seed/nonce reuse, decapsulation failures, ciphertext canonicality, implicit rejection/fallback secret, shared-secret binding, FO/transform preconditions, correctness/DFR and malformed-input behavior. DFR must be tied to exact noise/code/decoder, not copied across parameter versions.
5. Security strength: run a **version-pinned independently maintained code-based/ISD estimator** or independently verified source-supplied estimator for each applicable attack family and parameter set; log executable, inputs, cost model, output, commit, memory and success probability. Source-supplied tools are not independent corroboration; custom formula scripts are only cross-checks. Evaluate classical and quantum costs separately (do not universally halve exponent). If no suitable external estimator can be safely installed/executed, document attempted project-local acquisition, keep `SECURITY_STRENGTH` PARTIAL and ratings PENDING. Do **not** use `lattice-estimator` or BKZ as HQC security evidence.
6. Proof: reconstruct claimed IND-CCA theorem -> games/reductions -> QCSD/code assumptions and randomness/RO/ideal-cipher conditions as actually claimed. Audit oracle simulation, decryption failure, re-encryption/implicit rejection, transcript collisions, query/advantage/time losses. If a formal proof is claimed, execute at least one **source-derived, scheme-specific** computational/probabilistic obligation in an appropriate external checker (e.g. EasyCrypt/CryptoVerif for a game hop); generic smoke tests and paper reading do not count. A failed proof premise is not automatically a full IND-CCA break.
7. Implementation when supplied: run actual build/KAT, external static analysis, sanitizers on real encap/decap/parser paths, dynamic analysis where supported and ≥3 independent fuzz campaigns; exercise malformed ciphertexts, secret-dependent failure/timing, RNG, decoder and reference/optimized differential behavior. Attempt managed, project-local acquisition of missing required tools and preserve logs; unavailable required tools force PARTIAL/PENDING. Tool presence without actual execution is insufficient.
8. Each `DESIGN-*`, `PROOF-*`, `CODE-*` final finding needs exact source anchor, threat model, bilingual description/impact/mitigation, **complete executable/verifier-consumable reproduction source in the manifest**, command, expected/actual result, scope (`FULL_PARAMETERS`, `REDUCED_INSTANCE`, `ESTIMATOR_REPRODUCTION`, `FORMAL_COUNTEREXAMPLE`, `IMPLEMENTATION_HARNESS`), logs/evidence paths and limitations. Reproduce against the untouched target path wherever applicable; materialize code from the single manifest, never edit generated reproductions directly.
9. Confirm stability: deterministic tests ≥3 clean runs, stochastic independent seeds/keys ≥30, pinned estimator and formal checker ≥2, side-channel ≥5 independent batches, fuzz ≥3 independent campaigns. Preserve seed, command, exit status, runtime, environment fingerprint, output hash and contradictory runs. Record campaigns for all three priority tracks **even without findings**. `Severe`/`High` requires independent second-path confirmation. Toy-instance observation remains structural evidence, never a demonstrated full-parameter break.
10. Ratings are only `Severe/严重`, `High/高`, `Medium/中`, `Low/低` for complete in-scope dimensions; otherwise `PENDING` (out-of-scope dimension may be `NOT_APPLICABLE`). Never treat scanner severity, a mere proof gap, a failure probability estimate or absence of a finding as proof of a practical break. One `assessment_manifest.json` generates synchronized Chinese and English reports. Final publication requires `validate_manifest.py --final`, evidence hashes, and human source-faithfulness review; validation checks artifact integrity, not cryptanalytic truth.

## Workflow / 命令

```bash
export PROJECT_ROOT="$(pwd)"
export SKILL_ROOT="$PROJECT_ROOT/skills/hqc-security-assessment-skill" # adjust for another project-local installation
CASE_DIR="$(python3 "$SKILL_ROOT/scripts/init_assessment.py" --source PATH_TO_HQC_PACKAGE --project-root "$PROJECT_ROOT")"
python3 "$SKILL_ROOT/scripts/inventory_source.py" PATH_TO_HQC_PACKAGE --case-dir "$CASE_DIR"
# After intake, acquire the applicable code-based estimation, proof and implementation tools.
python3 "$SKILL_ROOT/scripts/ensure_security_tools.py" --project-root "$PROJECT_ROOT" --case-dir "$CASE_DIR" \
  --isd-estimator PATH_TO_PINNED_EXTERNAL_ISD_EXECUTABLE # add --proof-claimed and/or --code after intake as applicable
# Execute real scheme-specific external tools; record each executed capability, not just installation.
python3 "$SKILL_ROOT/scripts/record_tool_run.py" --help
# Populate source-derived facts, capability execution, campaigns and findings in assessment_manifest.json.
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json"
python3 "$SKILL_ROOT/scripts/materialize_reproductions.py" "$CASE_DIR/assessment_manifest.json"
# For each reproduction: run the exact command, then repeated stability checks; see --help.
python3 "$SKILL_ROOT/scripts/hash_evidence.py" "$CASE_DIR"
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json" --final
python3 "$SKILL_ROOT/scripts/render_report.py" "$CASE_DIR/assessment_manifest.json" --output-dir "$CASE_DIR"
```

Before any `--final` claim inspect actual target-key tests, IND-CCA game constraints (in particular forbidden challenge decapsulation), external estimator model/parameters, modeled theorem premise and original implementation execution. Incomplete cases may render **DRAFT / 草稿** bilingual reports with ratings PENDING, not a falsely certified result. Required outputs additionally include `reduction_graph.md`, `formalization_plan.md`, `evidence/` and per-finding `repro/` and stability bundles; preserve installation attempts under `evidence/tooling/`.
