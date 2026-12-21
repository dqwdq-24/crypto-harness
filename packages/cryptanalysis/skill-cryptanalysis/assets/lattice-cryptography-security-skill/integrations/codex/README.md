# Codex integration

This package is a native Agent Skill for Codex because the skill root contains exactly one `SKILL.md` plus its supporting `scripts/`, `references/`, and `assets/`.

## Project-local sandbox install

Place the whole skill directory at:

```text
<project>/.codex/skills/attice-cryptography-security-skill/
```

Do not install this Skill into a user-home Skill directory. Runtime code and Skill-managed dependencies must stay inside the active project sandbox.

From the skill root:

```bash
python scripts/install_product.py codex --project-root /path/to/project
```

The installer refuses to overwrite an existing installation unless `--force` is supplied.

## Runtime layout

Run from the project root. By default:

- Skill code: `<project>/.codex/skills/attice-cryptography-security-skill/`
- managed tools: `<project>/.attice/tools/`
- assessment cases/data: `<project>/.attice/cases/`

Set `ATTICE_PROJECT_ROOT` or pass `--project-root` when the current working directory is not the intended project root.

## Execution contract

Codex must:

1. read this `SKILL.md` before assessment actions;
2. run the bundled scripts from the project-local installed skill root;
3. keep all generated writable state under the active project by default;
4. preserve `assessment_manifest.json`, `repro/`, `evidence/`, and both bilingual reports;
5. run final manifest validation before presenting final severity conclusions.

`agents/openai.yaml` is UI metadata only. The security workflow remains defined by `SKILL.md` and the portable scripts.
