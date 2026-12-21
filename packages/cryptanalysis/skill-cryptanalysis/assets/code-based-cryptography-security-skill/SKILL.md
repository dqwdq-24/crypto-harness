---
name: code-based-cryptography-security-skill
description: Assess the design, proof, concrete attack costs, and implementation security of code-based post-quantum signatures, KEMs, and KEX schemes. Use for source-backed code-based algorithm security reviews and bilingual reproducible reports; do not apply lattice attack estimators to coding assumptions.
author: Anxiao Song
affiliation: CityU of Macau; Xidian University
created: 2026-10-05
creation_date: 2026-10-05
---

# Code-based cryptography security assessment

Assess a supplied **code-based** algorithm and its actual parameter sets. The output is one source-backed case manifest and synchronized Chinese/English security reports. This skill is adapted from `attice-cryptography-security-skill`'s evidence, stability, and report machinery; its hardness problems, attack catalog, estimator, and evaluation criteria are code-specific.

## Scope and source of criteria

Read [criteria-mapping.md](references/criteria-mapping.md) first. It maps every item in section 1, “算法安全性”, of `<project>/skills/pqagent-performance/references/公钥密码算法评估准则.pdf` to case evidence and report fields. The PDF states a query ceiling of **2^80** for signing and decapsulation queries when evaluating concrete security; record the actual model and bounds rather than assuming every theorem covers that ceiling. Performance and algorithm-characteristic sections of the PDF belong to separate evaluations.

Read [code-based-attack-checklist.md](references/code-based-attack-checklist.md) for design and attack-family selection, [tool-selection.md](references/tool-selection.md) for tool scope, and the inherited [evidence rules](references/evidence-rules.md), [stability policy](references/stability-validation.md), and [reproduction rules](references/reproduction-patterns.md) before finalizing findings.

## Assessment contract

1. Identify the exact submitted construction, version, source hashes, claimed notion, parameter sets, implementation and proof. Reconstruct the code family, field, length `n`, dimension `k`, error weight `t` or rank weight, parity-check/generator relation, secret structure, decoding and failure behavior, transforms, serialization, randomness and transcript. Do not infer a generic syndrome-decoding instance from a named scheme.
2. For a signature, test target-key recovery/equivalent signing capability and fresh-message forgery under EUF-CMA or fresh-signature forgery under SUF-CMA. For a KEM, assess the actual IND-CCA2 game, decapsulation oracle, implicit rejection and failure/reaction leakage. For a KEX, assess its claimed CK/CK+/eCK/eCK-PFS or other model, authentication and corruption/ephemeral-key exposure rules. A KEM by itself is not an authenticated KEX or proof of PFS.
3. For **each** parameter set, execute a pinned external code-based estimator on source-derived parameters. The default is `cryptographic_estimators` (CryptographicEstimators); [estimate_binary_sd.py](scripts/estimate_binary_sd.py) is a verified wrapper for generic **binary** syndrome decoding only. Record tool version, attack family, time/memory model, classical and supported quantum estimates. Review all applicable generic ISD/decoding, structural key-recovery, code-equivalence, low-weight, dual, rank-metric, and multi-target families; mark inapplicable families with a source-specific reason. An ISD estimate alone does not cover a structured code's other attacks. Do not infer a quantum estimate by halving a classical exponent.
4. Evaluate the PDF section 1 criteria explicitly: theoretical security notion; classical and quantum strength with a stated margin and query model; side-channel resistance; (perfect) forward secrecy; multi-key attacks; and temporary/long-term key reuse. Use `NOT_APPLICABLE` only with a scheme- and threat-model-specific reason. Unverified coverage remains `PENDING`, never “secure”.
5. Separate design, claimed proof and actual implementation. A proof gap is not a demonstrated break. If a proof is claimed, run at least one source-derived scheme-specific obligation in a suitable verifier and keep all axioms and unproved correspondence visible. For supplied code, actually run build/KATs, external static analysis, sanitizers, dynamic analysis where supported, and parser/verification fuzzing; measure secret-dependent behavior where feasible. Missing required execution keeps the corresponding coverage partial.
6. Every final finding needs executable reproduction source, exact command, expected and actual result, target scope, repeated stability evidence, and hashed logs. A toy instance is a structural demonstration only. Independently confirm Severe/High findings. Use the inherited four risk levels: `Severe`, `High`, `Medium`, `Low`; incomplete assessments use `PENDING`.

## Project-local workflow

Run from the assessment project. Set `SKILL_ROOT` to this directory and use `--project-root` explicitly if needed. Cases default to `<project>/.codebased/cases/`; prepared tools default to `<project>/.codebased/tools/`. Do not install tools during an assessment. A separate, explicit preparation run can use `CODEBASED_PREPARATION_STAGE=1 .../ensure_security_tools.py --prepare` with a reviewed tool root; `--no-install` only checks tools.

The preparation command is `CODEBASED_PREPARATION_STAGE=1 python3 "$SKILL_ROOT/scripts/ensure_security_tools.py" --case-dir "$CASE_DIR" --project-root "$PWD" --profile code-kem --prepare`; choose the matching profile. It installs only pinned CryptographicEstimators into a project-local virtualenv. Prepare missing static/dynamic/fuzzing tools separately, then repeat the read-only check.

```bash
CASE_DIR="$(python3 "$SKILL_ROOT/scripts/init_assessment.py" --source ALGORITHM_PATH --project-root "$PWD")"
python3 "$SKILL_ROOT/scripts/inventory_source.py" ALGORITHM_PATH --output "$CASE_DIR/source_inventory.json"
python3 "$SKILL_ROOT/scripts/ensure_security_tools.py" --case-dir "$CASE_DIR" --project-root "$PWD" --profile code-kem --no-install --manifest "$CASE_DIR/assessment_manifest.json"
python3 "$SKILL_ROOT/scripts/check_security_tools.py" --project-root "$PWD" --output "$CASE_DIR/tool_inventory.json"
# Use --profile code-signature or code-kex for those functions; add --proof-claimed and --code when applicable.
# Complete source map, decomposition, attack campaigns, criteria, and proof/code evidence in the manifest.
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json"
python3 "$SKILL_ROOT/scripts/render_report.py" "$CASE_DIR/assessment_manifest.json" --output-dir "$CASE_DIR"
# Only after all required work: materialize reproductions, hash evidence, then validate --final.
```

The renderer always identifies incomplete cases as **DRAFT / 草稿** and produces `security_assessment_report_zh.md` and `security_assessment_report_en.md`; [Chinese](assets/report-template-zh.md) and [English](assets/report-template-en.md) templates show the intended sections. A final report requires `validate_manifest.py --final` after actual tool runs, campaign repetition, and evidence hashing. Never turn a filled template or tool startup check into a security certification.
