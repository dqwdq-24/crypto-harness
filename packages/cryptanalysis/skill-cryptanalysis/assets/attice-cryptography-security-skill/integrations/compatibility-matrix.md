# Product compatibility matrix

| Product | Native skill discovery | Sandbox file access | Shell/Python execution | Recommended integration | Final assessment allowed |
|---|---|---|---|---|---|
| Codex | Yes, Agent Skills / `SKILL.md` | Host-dependent, normally yes in coding environments | Yes when shell/runtime is available | Install under `<project>/.codex/skills/`; keep tools/data under `<project>/.attice/` | Yes, when all final gates pass |
| OpenCode | Yes, `SKILL.md` skill discovery | Yes in coding workspace | Yes | Install under `<project>/.opencode/skills/`; keep tools/data under `<project>/.attice/` | Yes, when all final gates pass |
| DeepSeek via Codex | Inherited from Codex | Inherited from Codex | Inherited from Codex | Configure DeepSeek provider in Codex, then use the project-local Codex adapter | Yes, when all final gates pass |
| DeepSeek via OpenCode | Inherited from OpenCode | Inherited from OpenCode | Inherited from OpenCode | Connect DeepSeek provider in OpenCode, then use the project-local OpenCode adapter | Yes, when all final gates pass |
| Direct DeepSeek API without harness | No portable local-skill runtime assumed | No guaranteed sandbox workspace | No guaranteed shell | Analysis-only prompt/API use | No; execution-backed conclusions remain `PENDING` |

The product adapter may alter invocation syntax, prompts, or UI only. It must not weaken the core cryptographic assessment gates or move Skill-managed writable state outside the active project by default.
