# Generic CLI-capable agent adapter

Use this adapter for any coding/agent product that can read the skill directory and run shell/Python commands inside a sandbox.

1. Load `../SKILL.md` as the governing workflow.
2. Treat the active project directory as the writable sandbox root.
3. Keep Skill runtime code in the project-local Skill installation.
4. Keep managed tools under `<project>/.attice/tools/` and generated assessment cases under `<project>/.attice/cases/` by default.
5. Invoke only the bundled scripts in `../scripts/` plus external cryptanalytic tools selected by the workflow.
6. Keep `assessment_manifest.json` as the single machine-readable source of truth.
7. Generate both Chinese and English reports from the same manifest.
8. Run final validation before presenting a final severity conclusion.

Do not default to user-home caches, global package installation, or vendor temp directories. If the host cannot execute commands, do not synthesize tool outputs. Produce a planning/pre-assessment result only and mark unexecuted claims as `PENDING`.
