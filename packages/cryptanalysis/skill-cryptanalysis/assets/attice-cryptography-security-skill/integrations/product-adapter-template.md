# Product adapter template

Use this file as a thin wrapper when adapting the skill to another product.

## Product

- Product name:
- Native instruction file/format:
- Project-local Skill directory available: yes/no
- Sandbox-local file access available: yes/no
- Shell execution available: yes/no
- Python execution available: yes/no
- Persistent project data directory available: yes/no

## Required mapping

- Product instruction entrypoint -> `../SKILL.md`
- Product project root -> writable sandbox root
- Skill-managed tools -> `<project>/.attice/tools/`
- Assessment data -> `<project>/.attice/cases/`
- Command runner -> local sandbox shell/Python runner
- File artifact system -> `assessment_manifest.json`, `evidence/`, `repro/`, bilingual reports

## Prohibited adapter behavior

- Do not install the Skill or its managed dependencies into user-home/global locations by default.
- Do not rewrite security conclusions independently of the manifest.
- Do not remove repetition/stability requirements.
- Do not treat unavailable tooling as a passed test.
- Do not change severity vocabulary.
- Do not collapse reduced-parameter demonstrations into full-parameter breaks.
