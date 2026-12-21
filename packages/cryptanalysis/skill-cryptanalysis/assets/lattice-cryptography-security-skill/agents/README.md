# agents directory

This directory contains product-specific agent metadata only. It is not the source of truth for cryptographic assessment behavior.

- `openai.yaml`: OpenAI-facing UI/agent metadata.
- Core security-assessment rules live in `../SKILL.md`.
- Deterministic execution lives in `../scripts/`.
- Domain guidance lives in `../references/`.

Do not duplicate attack logic, severity rules, or evidence requirements in product metadata. Codex consumes the same root `SKILL.md` directly. OpenCode installs the same directory under its project-local native skills path. DeepSeek should use Codex or OpenCode as the execution host so the same workflow retains sandbox-local file, shell, evidence, and stability capabilities. Skill-managed tools and data default under the active project directory. See `../integrations/` for the supported adapters.
