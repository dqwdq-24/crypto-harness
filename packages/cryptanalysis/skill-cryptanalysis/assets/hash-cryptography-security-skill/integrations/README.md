# Project-local usage / 项目内挂载

This package is a portable Agent Skill: keep `SKILL.md`, `scripts/`, and `references/` together. For compatible hosts, place a copy in their **project-local** skill directory (for example `.agents/skills/hash-cryptography-security-skill/`, `.codex/skills/hash-cryptography-security-skill/`, or `.opencode/skills/hash-cryptography-security-skill/`) and reload that host's skill index. You may also load the package from this repository's `skills/` directory when the host supports a project skill path. Do not write into a home-global installation without explicit user authorization. Host metadata is optional and must not weaken execution/reproduction gates.

Run scripts from the project root; `SKILL_ROOT` points to the installed skill. DSH skill discovery for the **current session** may require a host reload after installing; writing source files here alone does not prove the skill has appeared in the running catalog.
