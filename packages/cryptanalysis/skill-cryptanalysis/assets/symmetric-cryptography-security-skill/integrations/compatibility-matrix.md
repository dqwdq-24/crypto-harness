# Product compatibility matrix

| Product | Native skill discovery | File/shell access | Recommended integration | Final assessment allowed |
|---|---|---|---|---|
| Codex | Yes, `SKILL.md` | Host-dependent; normally available in coding workspaces | Install under `<project>/.codex/skills/` | Yes, after all gates pass |
| OpenCode | Yes, `SKILL.md` | Yes in a coding workspace | Install under `<project>/.opencode/skills/` | Yes, after all gates pass |
| DeepSeek via Codex | Inherited from Codex | Inherited from Codex | Configure DeepSeek as provider, then use the Codex adapter | Yes, after all gates pass |
| DeepSeek via OpenCode | Inherited from OpenCode | Inherited from OpenCode | Configure DeepSeek as provider, then use the OpenCode adapter | Yes, after all gates pass |
| DeepSeek Harness (DSH) | `$DSH_HOME/skills` | Depends on the configured harness sandbox | Run `install-dsh.sh` and select this skill | Yes, when shell/evidence gates pass |
| Direct DeepSeek API | No local skill runtime assumed | No guaranteed workspace or shell | Analysis/planning only | No; execution claims remain `PENDING` |

The provider or UI may alter prompts and invocation syntax, but it must not remove
stability repetitions, independent validation for `Severe`/`High` findings, or the
manifest and evidence checks.
