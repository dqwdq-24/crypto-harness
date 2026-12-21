# OpenCode integration

OpenCode can load the package natively as an Agent Skill. Install the complete
directory into the project-local path:

```text
<project>/.opencode/skills/symmetric-cryptography-security-skill/
```

Install it with:

```bash
python3 scripts/install_product.py opencode --project-root /path/to/project
```

Optional wrappers are included for teams that want a named agent and command:

```text
<project>/.opencode/agents/symmetric-cryptography-security.md
<project>/.opencode/commands/symmetric-cryptography-assess.md
```

Copy those files only when desired. The wrappers load the same root `SKILL.md`; they
do not replace its Docker, evidence, stability, or manifest-validation gates.
