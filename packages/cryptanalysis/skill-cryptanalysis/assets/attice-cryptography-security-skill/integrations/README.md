# Cross-product integration

The skill core is product-neutral, but execution is sandbox/project-local. The supported first-class targets are Codex, OpenCode, and DeepSeek-backed Codex/OpenCode.

## Source of truth

Use these files as the authoritative assessment implementation:

- `../SKILL.md` -- workflow, attack priorities, security rules, completion gates;
- `../scripts/` -- deterministic inventory, validation, stability, hashing, installation, and report generation;
- `../references/` -- lattice attack checklists, evidence rules, reproduction rules;
- `../assets/` -- bilingual report templates.

Product adapters must never fork or weaken the cryptanalytic logic.

## Sandbox contract

A compatible host must keep Skill-managed execution state inside the active project by default:

- Skill runtime code in the project-local host Skill directory;
- managed dependencies in `<project>/.attice/tools/`;
- generated cases/evidence/reports in `<project>/.attice/cases/`.

Do not default to user-home caches, user-local Skill installations, system-wide package installation, or vendor temp directories.

## Supported targets

- `codex/README.md` -- native project-local Codex Agent Skills installation and execution.
- `opencode/README.md` -- native project-local OpenCode skill installation plus optional agent/command wrappers.
- `deepseek/README.md` -- DeepSeek as the model provider behind Codex or OpenCode.
- `compatibility-matrix.md` -- capability and final-assessment matrix.

## Host adapter contract

A compatible host must:

1. read `SKILL.md` and supporting files;
2. access the supplied algorithm source tree;
3. execute Python 3 and required local cryptanalytic commands inside the sandbox;
4. preserve generated artifacts and logs under the project directory by default;
5. invoke commands with an explicit working directory;
6. keep `assessment_manifest.json` as the single machine-readable source of truth;
7. generate Chinese and English reports from the same manifest;
8. pass final validation before publishing final severity conclusions.

If a host cannot execute local commands, it may do source review and planning only. Unexecuted claims remain `PENDING`.

Use `../scripts/check_product_compat.py` before packaging and `../scripts/install_product.py` for supported project-local Codex/OpenCode installation locations.
