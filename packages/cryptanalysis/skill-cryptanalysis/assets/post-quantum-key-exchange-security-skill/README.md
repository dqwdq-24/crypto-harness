# Post-Quantum Key Exchange Security Skill / 后量子密钥交换安全评测

通用、**按构造与安全游戏分流**的本地授权评测脚手架；覆盖 `KEM`、交互式 `AKE`、`HYBRID_KEM`、`HYBRID_AKE`。不是具体算法的既有评测结果，也不预设参数、安全位数或攻击成功。请从 [SKILL.md](<SKILL.md>) 开始，然后读 [路由与游戏](<references/routing-and-games.md>)、[证据纪律](<references/assessment-and-evidence.md>)、[manifest 契约](<references/manifest-contract.md>)、[报告映射](<references/report-mapping.md>) 和 [背景来源](<references/sources.md>)。

**优先目标：** KEM 路由为 `KEY_RECOVERY` / `CHALLENGE_ATTACK` / `SECURITY_STRENGTH`，AKE 路由为 `SESSION_KEY_RECOVERY` / `SESSION_ATTACK` / `SECURITY_STRENGTH`；每个参数集另必测 `CORRECTNESS_DFR`。IND-CPA/IND-CCA 的合法挑战查询与 AKE 的 partnering/freshness/Test/Reveal/Corrupt 不可互相替代；hybrid 要明确安全组合器与身份/转录/协商绑定，不能把传统、格、码基或同源攻击混用。

工具 CLI（先运行 `--help` 核对真实接口）：

```text
scripts/init_assessment.py --project-root ROOT [--source PATH] [--name NAME] [--route KEM|AKE|HYBRID_KEM|HYBRID_AKE]
scripts/validate_manifest.py MANIFEST [--final]
scripts/hash_evidence.py CASE
scripts/run_stability_suite.py --command CMD --workdir DIR --kind deterministic|stochastic|estimator|formal|fuzzing|side_channel --runs N --output-dir DIR [--expect TOKEN]
scripts/render_report.py MANIFEST [--output-dir DIR] [--force]
```

在工程中执行、只对授权的本地版本化目标做实验：

```bash
ROOT="$(pwd)"
SKILL="$ROOT/skills/post-quantum-key-exchange-security-skill"
CASE="$(python3 "$SKILL/scripts/init_assessment.py" --project-root "$ROOT" --route KEM --source PATH_TO_AUTHORIZED_TARGET --name SOURCE_DEFINED_NAME)"
python3 "$SKILL/scripts/validate_manifest.py" "$CASE/assessment_manifest.json"
python3 "$SKILL/scripts/render_report.py" "$CASE/assessment_manifest.json" --output-dir "$CASE"
# 只有在完成真实攻击/强度/正确性/证明/代码等适用评测、哈希与人工复核后：
python3 "$SKILL/scripts/hash_evidence.py" "$CASE"
python3 "$SKILL/scripts/validate_manifest.py" "$CASE/assessment_manifest.json" --final
```

案例默认位于 `<project>/.pq-key-exchange/cases/`，项目内受管工具 `<project>/.pq-key-exchange/tools/`。初始化得到 **DRAFT 草稿**，`run_stability_suite.py` 的 exit/marker 和 CLI 单元测试不会判断密码学成功；必须独立验证真实目标公钥/会话、游戏限制和实际执行。中英四章报告出自一个 manifest：第 1 章包含算法信息、问题总览、工具汇总和评估结论，第 2–4 章分别记录设计、证明和代码问题。即便 `--final` 结构校验通过，也不得声称它独立鉴定了攻击、证明、强度或完整代码覆盖。文档描述的 schema 以当前脚本实际校验为准，发现不一致时记录并对齐，而非补造测试证据。
