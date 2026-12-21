# DeepSeek Harness integration

DeepSeek is supported as the model provider behind a shell-capable Agent Skills host.
The preferred hosts are Codex and OpenCode. The same `SKILL.md`, scripts, references,
manifest schema, and evidence policy remain authoritative.

## DeepSeek + Codex

1. Configure the DeepSeek provider and model in Codex's provider settings.
2. Install this skill with `integrations/codex/README.md` or
   `python3 scripts/install_product.py deepseek --host codex --project-root /path/to/project`.
3. Select the DeepSeek model and request `symmetric-cryptography-security-skill`.

## DeepSeek + OpenCode

1. Connect the DeepSeek provider in OpenCode's provider configuration.
2. Install this skill with `integrations/opencode/README.md` or
   `python3 scripts/install_product.py deepseek --host opencode --project-root /path/to/project`.
3. Select the DeepSeek model and invoke the skill directly or use the optional
   `symmetric-cryptography-assess` command.

`install-dsh.sh` remains available for DeepSeek Harness installations that use
`$DSH_HOME/skills`; project-local `install_product.py` is preferred when the harness
supports a project sandbox. For the standalone harness:

```bash
DSH_HOME="$HOME/.dsh" bash install-dsh.sh --force
```

Then select `symmetric-cryptography-security-skill` in DSH. The harness must still
provide local source access, shell/Python execution, and persistent case artifacts
before an execution-backed conclusion can be made.

## Direct API limitation

A direct DeepSeek API call without a local execution harness cannot guarantee source
access, shell execution, repeated campaigns, or evidence retention. Such a run may
produce a source/theory review, but all unexecuted claims stay `PENDING` and no
finding may be marked `CONFIRMED`.

Never store DeepSeek credentials in this package, case manifests, reproduction code,
logs, or reports. Configure them only in the host product.
