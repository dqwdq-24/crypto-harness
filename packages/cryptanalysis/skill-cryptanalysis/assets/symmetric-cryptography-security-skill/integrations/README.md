# Cross-product integration

The assessment workflow is product-neutral. `SKILL.md`, `scripts/`, and `references/`
remain the single source of truth for Codex, OpenCode, and DeepSeek-backed runs.
Adapters may change installation and invocation syntax only; they must not weaken
reproduction, stability, evidence, or manifest-validation requirements.

## Sandbox contract

Install the skill project-locally and keep writable assessment state in the active
project. Do not use a home-global skill copy or provider cache as the default for
case data. A host must provide:

1. access to `SKILL.md` and all supporting files;
2. local source/file access and shell/Python execution;
3. an explicit working directory for every command;
4. persistent `assessment_manifest.json`, logs, evidence, and reports;
5. final validation before reporting a completed security conclusion.

When a host cannot execute commands, source review and planning are allowed, but
execution-dependent claims remain `BLOCKED` or `PENDING`.

## Installation helper

From the skill root:

```bash
python3 scripts/install_product.py opencode --project-root /path/to/project
python3 scripts/install_product.py codex --project-root /path/to/project
python3 scripts/install_product.py deepseek --host opencode --project-root /path/to/project
```

Use `--force` only when replacing that exact project-local installation. Run the
compatibility check before packaging:

```bash
python3 scripts/check_product_compat.py
```
