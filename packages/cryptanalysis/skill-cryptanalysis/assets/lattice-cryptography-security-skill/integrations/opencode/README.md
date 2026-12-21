# OpenCode integration

OpenCode can load this package natively as an Agent Skill. Do not create a second copy of the cryptanalytic workflow.

## Project-local sandbox install

Place the whole skill directory at:

```text
<project>/.opencode/skills/attice-cryptography-security-skill/
```

Do not install this Skill into a user-home Skill directory. Runtime code and Skill-managed dependencies must stay inside the active project sandbox.

From the skill root:

```bash
python scripts/install_product.py opencode --project-root /path/to/project
```

## Runtime layout

Run from the project root. By default:

- Skill code: `<project>/.opencode/skills/attice-cryptography-security-skill/`
- managed tools: `<project>/.attice/tools/`
- assessment cases/data: `<project>/.attice/cases/`

Set `ATTICE_PROJECT_ROOT` or pass `--project-root` when needed.

## Optional agent wrapper

Copy `integrations/opencode/agents/attice-security.md` to:

```text
<project>/.opencode/agents/attice-security.md
```

## Optional command wrapper

Copy `integrations/opencode/commands/attice-assess.md` to:

```text
<project>/.opencode/commands/attice-assess.md
```

Then invoke the command with the algorithm source path or assessment request as its argument.

## Execution contract

OpenCode must preserve the same gates as Codex: reproduction code, repeated stability tests, independent validation for Severe/High findings, evidence hashing, bilingual reports, and final manifest validation. All writable runtime state defaults under the project directory.
