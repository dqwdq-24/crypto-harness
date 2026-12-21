---
name: hash-cryptography-security-skill
description: 对杂凑（哈希）基后量子数字签名（如 XMSS、LMS/HSS、SPHINCS+/SLH-DSA）开展证据驱动的密钥伪造、签名伪造、具体安全强度、证明与实现评测，输出以被测算法命名的中英双语报告。
author: Anxiao Song
affiliation: CityU of Macau; Xidian University
created: 2026-10-05
creation_date: 2026-10-05
---

# Hash-based post-quantum cryptography security assessment / 杂凑基后量子密码安全评测

## Scope and invariant

Assess a **specific, versioned hash-based post-quantum signature**, not every hash-based primitive indiscriminately. Stateful XMSS/XMSS^MT and LMS/HSS, and stateless SPHINCS+/SLH-DSA have distinct signing-state, few-time-signature and proof assumptions. Follow the existing lattice skill's evidence discipline and **four-section report template**, not its LWE/SIS attack model, lattice estimators, or key distribution. For a hash-based KEM, first design a separately justified security model; do not pretend signature tracks apply. Read `references/hash-decomposition.md`, `references/attack-checklist.md`, `references/estimation-and-tools.md`, `references/proof-obligations.md`, `references/evidence-and-stability.md`, `references/manifest-contract.md`, `references/report-mapping.md` and `references/sources.md` before a case.

Root `SKILL.md`, `scripts/` and `references/` are the portable source of truth; no host-specific metadata may change evidence gates. Install this skill within the active project; keep cases at `<project>/.hash-pq/cases/` and managed tools at `<project>/.hash-pq/tools/`. Do not install under a user-home/system path or use apt/sudo. Assess only supplied sources and local authorized instances. A host without shell access may draft analysis only and must leave execution-backed conclusions `PENDING`.

## Mandatory workflow

1. **Source intake.** Inventory/hash the provided spec/paper and revision, reference/optimized implementation, all parameter sets, KATs, theorem/proof, build scripts and test vectors. Record source page/section/file/line anchors and version/commit. Never fabricate source-specific values. If no assessed package is supplied, provide a plan rather than asserting an evaluation occurred. Obtain/verify the *actual algorithm name* against the source, then set `algorithm.name_verified=true` in the manifest; it determines both report filenames and the algorithm name shown in section 1 (the report title line is the fixed report family title `杂凑基后量子密码安全评测报告` / `Hash-Based Post-Quantum Security Assessment Report`).
2. **Decomposition before tests.** Write `source_map.md`, `hash_decomposition.md`, `algorithm_spec.md`, `attack_surface.md`, and `security_model.md`. For every set map hash/PRF/tweakable-hash instantiations, n, address encoding and domain separation, WOTS+/LM-OTS chains, FORS where used, Merkle/hypertree height/layers, authentication paths, signing-state lifecycle (stateful only), message digest/randomization, keys, sign/verify equations, keygen seeds, randomness and encodings to exact sources. Draw dependencies `secret seeds/state → one-time/few-time leaves → tree root/public key → signature/transcript → verification constraints → hash assumptions`. Explicitly mark components not applicable to the target.
3. **Priority A — `KEY_FORGERY`.** Test recovery/derivation of an equivalent signing capability *for the target public key*, not registration of a fresh attacker-owned key. Examine exposed seeds/PRF outputs, repeated OTS leaves, compromised or rolled-back state, duplicate indices across concurrency/backups, key derivation/domain collisions, weak seeds, leaf/root binding and side channels. For stateless schemes examine FORS/OTS reuse/collisions according to source distribution, without assuming state reuse. State attacker access, exact equations, source-backed scope and remaining prerequisite; distinguish toy demonstration from full-parameter break.
4. **Priority B — `SIGNATURE_FORGERY`.** Evaluate a fresh-message valid signature under the target verifier for EUF-CMA; if SUF-CMA is claimed, separately examine a new signature on an old message. Test WOTS/OTS chain reuse, FORS index collisions, tree authentication/path manipulation, hash preimage/second-preimage/multitarget attacks, address/domain confusion, transcript binding, deterministic/randomized message digest, state exhaustion, noncanonical encodings and verifier/parser differentials. A self-generated public key or known-message replay is not a forgery. Only call `DEMONSTRATED` after untouched target verifier accepts under the claimed game.
5. **Priority C — `SECURITY_STRENGTH`.** For each parameter set and applicable attack family, execute a *pinned external hash-signature security analysis/estimator* or independently verified source-supplied analysis tool with reproduced inputs. Record PRF/hash instantiation, effective output/security bits, OTS/FORS/tree probabilities and query bounds, classical/quantum preimage/collision and applicable multitarget costs, memory, success probability, cost metric and version/commit. Quantum costs must reflect the actual primitive/attack, not a blanket exponent halving. Do not use lattice-estimator/ISD or a self-written formula alone to claim completed coverage. Attempt safe project-local acquisition, preserve installation logs, retry; if unavailable keep coverage `PARTIAL` and ratings `PENDING`.
6. **Additional design checks.** Assess correctness, finite index/leaf budget, atomic persistence/crash rollback/backups/concurrency for stateful signing, high-leaf-count/stateless reuse as appropriate, seed/RNG/PRF separation, context and message binding, canonical parsing, size/overflow, side channels, state exhaustion and fault recovery. Keep design/proof/code evidence distinct.
7. **Proof dimension.** Create `reduction_graph.md`, `formalization_plan.md`; map exact target theorem, game hops, hash/PRF/tweakable-hash assumptions, multi-user/query losses, randomized hashing, state safety and quantum ROM claims. When source claims a formal theorem, execute at least one *source-derived scheme-specific* formal/probabilistic obligation with an appropriate independent checker, e.g. EasyCrypt/CryptoVerif for game hop; a smoke test or manual reading cannot complete proof coverage. A proof gap alone is not an exploit.
8. **Code dimension, when supplied.** Run real build/KAT; external static analysis, sanitizer-instrumented sign/verify/parsing and state paths, dynamic analysis where supported and ≥3 independent fuzz campaigns. Compare reference vs optimized behavior; test concurrency/rollback with real stateful signer if applicable. Record actual commands/versions/logs. Missing required tool ⇒ attempt project-local installation, preserve failures, and remain `PARTIAL/PENDING`. Tool presence is not execution.
9. **Evidence and reproduction.** For each `DESIGN-*`, `PROOF-*`, `CODE-*` finding provide exact anchor, bilingual name/description/result/impact/remediation, threat model, severity, complete executable/verifier-consumable reproduction source embedded in `assessment_manifest.json`, exact command, expected/actual, scope, limitations, evidence and stability. Materialize from manifest; never edit generated copies. Deterministic ≥3 runs, independent stochastic keys/seeds ≥30, pinned external estimators/formal checkers ≥2, side-channel ≥5 batches and fuzz ≥3 campaigns; retain contradictory runs. All three tracks require confirmed campaigns for *each* parameter set even for supported negative findings. `Severe`/`High` require independent confirmation. Toy evidence never upgrades to a practical full-parameter break.
10. **Rating and reporting.** Use `Severe/严重`, `High/高`, `Medium/中`, `Low/低`; incomplete required coverage stays `PENDING/暂不评级（评测未完成）`; excluded dimensions use `NOT_APPLICABLE`. Generate both reports from one manifest in the canonical Chinese/English four-section layout: section 1 contains algorithm information plus the global finding overview, tool summary and conclusion; sections 2, 3 and 4 contain design, formal-proof and code findings respectively. Each finding detail heading is `### {id}`. Reports MUST use the **verified assessed algorithm name** in section 1 and in the filenames `<safe-algorithm-name>_security_assessment_report_zh.md` and `_en.md`, never a generic report filename. Require SHA-256 evidence hashes, `validate_manifest.py --final`, and human source-faithfulness review for FINAL. A structural validator cannot certify cryptanalytic claims.

## Project-local commands

```bash
export PROJECT_ROOT="$(pwd)"
export SKILL_ROOT="$PROJECT_ROOT/skills/hash-cryptography-security-skill" # adjust for another project-local installation
CASE_DIR="$(python3 "$SKILL_ROOT/scripts/init_assessment.py" --source PATH_TO_HASH_SIGNATURE_PACKAGE --algorithm-name 'ACTUAL_SCHEME_NAME' --project-root "$PROJECT_ROOT")"
python3 "$SKILL_ROOT/scripts/inventory_source.py" PATH_TO_HASH_SIGNATURE_PACKAGE --case-dir "$CASE_DIR"
# After intake, source-verify algorithm.name and set algorithm.name_verified=true;
# pin external_hash_security_tool.name/version in the manifest before inventory.
# Supply an actual external hash analyzer executable; see --help for proof/code options.
python3 "$SKILL_ROOT/scripts/ensure_security_tools.py" --project-root "$PROJECT_ROOT" --case-dir "$CASE_DIR" \
  --hash-analyzer PATH_TO_PINNED_EXTERNAL_HASH_SECURITY_ANALYZER # add --proof-claimed and/or --code after intake
# Populate the manifest with source-backed facts and actually executed tool/campaign records.
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json"
python3 "$SKILL_ROOT/scripts/materialize_reproductions.py" "$CASE_DIR/assessment_manifest.json"
# Run exact reproduction commands and repeated stability suites; hash evidence before final validation.
python3 "$SKILL_ROOT/scripts/hash_evidence.py" "$CASE_DIR"
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json" --final
python3 "$SKILL_ROOT/scripts/render_report.py" "$CASE_DIR/assessment_manifest.json" --output-dir "$CASE_DIR"
```

If final validation fails, reports MUST be visibly `DRAFT / 待验证` and ratings `PENDING` for incomplete dimensions; never imply certification. Required case artifacts include decomposition, source map, security model, reduction graph, formalization plan, manifest, tool/experiment logs, per-finding reproductions/stability, evidence hashes and the two algorithm-named bilingual reports.
