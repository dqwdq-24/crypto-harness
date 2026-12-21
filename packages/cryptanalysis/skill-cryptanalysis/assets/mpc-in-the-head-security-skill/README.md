# MPC-in-the-Head signature security skill

A source-first, version-specific **digital-signature** assessment workflow. `PICNIC_LIKE`, `SDITH_LIKE`, `MQDSS_LIKE` and `OTHER` are intake hints only; derive the real relation and protocol from the supplied version before testing. No algorithm was assessed while preparing this package. KEM/PKE are unsupported pending a separately designed model; do not adapt the signature manifest by renaming the game.

Start with [SKILL.md](SKILL.md), then read **all** [references](references/): [routing](references/family-routing.md), [decomposition](references/scheme-decomposition.md), [attacks](references/attack-checklist.md), [strength/tools](references/strength-and-tools.md), [proof/code](references/proof-and-code.md), [evidence/stability](references/evidence-and-stability.md), [manifest/CLI](references/manifest-contract.md), [report mapping](references/report-mapping.md), [sources](references/sources.md). This package separates design, proof and code findings, and prioritizes `KEY_FORGERY`, `SIGNATURE_FORGERY`, `SECURITY_STRENGTH` for **each** target parameter set.

Case data are project-local at `<project>/.mpc-in-head/cases/`; managed tools belong at `<project>/.mpc-in-head/tools/`. Scripts are interfaces for draft creation, structural validation, report rendering, hashing and run logging—not built-in MPCitH attack implementations or a certificate. Inspect `scripts/* --help` and [manifest obligations](references/manifest-contract.md) for exact interfaces. For example, once a concrete source is authorized:

```bash
PROJECT_ROOT="$(pwd)"
SKILL_ROOT="$PROJECT_ROOT/skills/mpc-in-the-head-security-skill"
CASE_DIR="$(python3 "$SKILL_ROOT/scripts/init_assessment.py" --project-root "$PROJECT_ROOT" --source PATH_TO_VERSIONED_SIGNATURE --name EXACT_SOURCE_NAME --family OTHER)"
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json"
# Conduct source-specific, independently checked assessment and record/repeat/hash actual evidence.
python3 "$SKILL_ROOT/scripts/hash_evidence.py" "$CASE_DIR"
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json" --final
python3 "$SKILL_ROOT/scripts/render_report.py" "$CASE_DIR/assessment_manifest.json" --output-dir "$CASE_DIR"
```

These illustrative commands were **not** executed against a signature. `--final` enforces structural gates. When data, attacks, a compatible independent estimator or a required experiment are missing, report DRAFT and `PENDING`, not a security claim. The two reports use the verified algorithm name, with `<safe-name>_security_assessment_report_{zh,en}.md` filenames.
