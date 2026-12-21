# Codex integration

This package is a native Agent Skill. Install the complete directory into the
project-local Codex skill path:

```text
<project>/.codex/skills/symmetric-cryptography-security-skill/
```

From the skill root, run:

```bash
python3 scripts/install_product.py codex --project-root /path/to/project
```

The installer refuses to overwrite an existing target unless `--force` is supplied.
Run from the project root and keep case data, logs, and reports in that project.
`agents/openai.yaml` is display metadata only; the security workflow is defined by
the root `SKILL.md` and the portable scripts.
