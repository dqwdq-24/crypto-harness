# DeepSeek integration

DeepSeek compatibility is provided by using DeepSeek as the model provider behind a shell-capable Agent Skills host. The preferred hosts are Codex and OpenCode.

DeepSeek itself is not treated as a separate copy of the skill. The exact same `SKILL.md`, scripts, manifest schema, reproduction bundles, stability policy, and report generator remain authoritative.

## Mode A: DeepSeek + Codex

1. Configure Codex to use an official DeepSeek model provider according to the current DeepSeek integration documentation.
2. Install this skill into Codex using `integrations/codex/README.md`.
3. Start Codex with the DeepSeek model selected.
4. Explicitly request `attice-cryptography-security-skill` if automatic skill selection is uncertain.

This mode preserves Codex file/shell execution while using DeepSeek for model reasoning.

## Mode B: DeepSeek + OpenCode

1. Connect OpenCode to the DeepSeek provider using OpenCode's provider connection flow.
2. Install this skill into OpenCode using `integrations/opencode/README.md`.
3. Select a DeepSeek model in OpenCode.
4. Run the skill directly or use the optional `attice-security` agent and `attice-assess` command wrappers.

## Direct DeepSeek API limitation

A direct chat/API call to DeepSeek without a local execution harness cannot by itself satisfy this skill's professional assessment requirements because it cannot guarantee local source access, shell execution, repeated attack campaigns, evidence retention, or final hash verification.

When only a direct API is available:

- permit source review, algorithm decomposition, attack planning, and report drafting;
- mark all unexecuted attack/tool claims `PENDING`;
- do not mark a finding `CONFIRMED`;
- do not claim the algorithm is secure because no executable break was demonstrated.

## Credential rule

Never store DeepSeek API keys in the skill package, `assessment_manifest.json`, reproduction code, logs, or reports. Provider credentials belong only in the host product's credential/configuration mechanism.
