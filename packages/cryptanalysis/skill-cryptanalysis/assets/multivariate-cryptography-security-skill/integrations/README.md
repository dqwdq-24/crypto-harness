# Project-local host usage

Load the exact root `SKILL.md` together with its relative `references/` and `scripts/`; neither a UI prompt nor product metadata may alter the final validation rules.

- **Generic shell-capable agent / DeepSeek Harness:** point the agent to this project-local `SKILL.md`; set `SKILL_ROOT` to its containing directory and run from the active project. Creating the source package alone does not register it in DSH; the current DSH installation is a separate step.
- **Codex:** run `python3 scripts/install_product.py --project-root PROJECT --product codex` to copy the unmodified package under `<project>/.codex/skills/multivariate-cryptography-security-skill/`; then ask the host to load its `SKILL.md`.
- **OpenCode:** run `python3 scripts/install_product.py --project-root PROJECT --product opencode` to install under `<project>/.opencode/skills/multivariate-cryptography-security-skill/`; then ask the host to load its `SKILL.md`.
- **DeepSeek model:** use any shell-capable host loading this exact local package; provider-only API without filesystem execution is analysis-only/PENDING.

Never write API keys into the skill or evidence. A global installation needs explicit permission and is deliberately not performed by this package. Only `validate_manifest.py --final` can certify that the machine-checkable evidence gates are met.
