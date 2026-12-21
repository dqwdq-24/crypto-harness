---
name: isogeny-cryptography-security-skill
description: 对基于椭圆曲线同源的后量子 KEM/PKE/签名（如 SIDH/SIKE、CSIDH、SQIsign）按构造分流开展证据驱动的密钥恢复、密文攻击或签名伪造、具体强度、证明与实现评测，生成以被测算法命名、格密码报告风格的中英双语报告。
author: Anxiao Song
affiliation: CityU of Macau; Xidian University
created: 2026-10-05
creation_date: 2026-10-05
---

# 同源密码安全评测 / Isogeny cryptography security assessment

## 范围与安全边界

只评测用户提供且有明确版本的**具体构造**。先读取 `references/family-checklist.md` 和 `assets/report-template-{zh,en}.md`；没有规范、实现或参数来源时只给评测计划，不编造攻击或位安全性。对每个结论注明文献版本、来源页/行、测试对象与攻击模型。SIKE/SIDH 的历史攻击**不能**无条件外推至 CSIDH、SQIsign 或任意同源方案；也不能因某类攻击未复现就宣称安全。所有复现仅针对获授权的本地输入，下载或执行外部代码需核实来源，工具及数据存于项目内 `.isogeny/`。

## 同源结构先行、按用途分流

在运行攻击前完成 `source_map.md`、`isogeny_decomposition.md`、`attack_surface.md`、`security_model.md`：记录被测算法名称/版本、源码 commit 和 SHA-256、参数集、域 `p`/基域或扩域、起始曲线与端环（如有）、同源次数/核、公开不变量与辅助点/像、密钥生成/交换或签名/验证方程、同源路径分布、编码与哈希、证书/证明或密文验证、安全游戏、困难假设与参数到源码的映射。画出随机性 → 私密同源路径/核 → 公钥/证明/密文 → 验证或解封装 → 假设的依赖图；不假定所有同源家族共享数学关系。

对每个参数集分别执行三条优先路径（`campaigns` 包括阴性实验、种子、次数、命令、日志和限制）：

- KEM/PKE：`KEY_RECOVERY`（目标公钥下恢复私钥或等价解封装能力）、`CIPHERTEXT_ATTACK`（严格依照所声称 IND-CPA/IND-CCA 游戏，挑战密文不可交解封装 oracle）、`SECURITY_STRENGTH`（经典/量子具体攻击成本）。普通合法封装不是密文攻击。
- 签名：`KEY_FORGERY`（目标公钥下等价签名能力）、`SIGNATURE_FORGERY`（指定 EUF-CMA/SUF-CMA 游戏中的新鲜有效签名）、`SECURITY_STRENGTH`。仅攻击者自有公钥的签名不能证明目标公钥遭攻破。

SIDH/SIKE 额外检查辅助扭点像/公开附加信息、秘密同源核恢复、验证/FO 转换和版本适用的 Castryck–Decru 等攻击；CSIDH 检查类群作用、指数采样、曲线验证和侧信道；SQIsign 检查四元数/理想到同源的转换、识别/响应、零知识与 Fiat–Shamir 绑定。仅当**源码与版本支持**时才使用这些检查。哈希型或其他同源构造要先重建自己的方程与安全游戏；不将 KEM 检查套用签名。具体强度必须使用已运行、版本固定、适用于该构造的独立外部攻击实现/评估器及来源推导的参数；自写脚本只作交叉核验。分别记录时间、内存、成功率、成本单位和量子模型；不可机械地把经典位数减半。无法取得适合的评估器则保留 `PARTIAL/PENDING`。

## 证明、代码与证据门禁

证明按定理 → 游戏跳跃 → 同源假设 → 损失/前提绘制 `reduction_graph.md`、`formalization_plan.md`。声称形式证明时须运行来源导出的、**方案特定**的 EasyCrypt/CryptoVerif 或适用的外部形式工具义务；启动测试不算证明。证明缺口不等于方案已被攻破。若提供实现，则在目标代码路径上实际执行构建/KAT、独立静态分析、ASan/UBSan、动态分析与至少三轮独立 fuzz（密钥/曲线/密文/签名解析及验证按用途选择）；工具缺失时记录安装尝试与能力缺口，不冒称已执行。工具安装限定项目局部，失败保持 `PENDING`。

每个 `DESIGN-*`、`PROOF-*`、`CODE-*` 最终发现都必须提供来源锚点、目标安全游戏、影响/限制、中英双语结果、严重度、**可执行完整复现源码**、精确命令、预期与实际输出、运行证据、环境/版本/哈希及稳定性记录。全参数成功与缩小参数结构演示必须严格区分。确定性复现至少 3 次，随机攻击至少 30 个独立种子，评估器/形式验证至少 2 次，侧信道至少 5 批，fuzz 至少 3 轮；保留失败或矛盾记录。`Severe/严重` 和 `High/高` 必须另有独立验证路径；否则不可作为最终发现。仅允许 `Severe/High/Medium/Low` 四个最终风险等级；不满足任一必要门禁用 `PENDING`。人工分析、扫描器标签、单次成功和小参数实验不能替代完整证据。

## 可执行工作流

在项目目录运行（工具安装/运行和攻击实验仍需按上文独立执行）：

```bash
SKILL_ROOT="<project>/skills/isogeny-cryptography-security-skill"
CASE_DIR="$(python3 "$SKILL_ROOT/scripts/init_assessment.py" --source "<source-path>" --name "<被测算法名称>" --family "<SIDH-SIKE|CSIDH|SQIsign|OTHER>" --category "<KEM|PKE|SIGNATURE>")"
# 完善 case 内 assessment_manifest.json，提供精确的 source anchors、campaigns、tools、findings
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json"
python3 "$SKILL_ROOT/scripts/materialize_reproductions.py" "$CASE_DIR/assessment_manifest.json"
# 使用 run_stability_suite.py 对真实复现命令重复验证，写回 manifest 中稳定性记录
python3 "$SKILL_ROOT/scripts/render_report.py" "$CASE_DIR/assessment_manifest.json" --lang both
# 完成外部工具、复现、稳定性和人工来源核对后：
python3 "$SKILL_ROOT/scripts/hash_evidence.py" "$CASE_DIR"
python3 "$SKILL_ROOT/scripts/validate_manifest.py" "$CASE_DIR/assessment_manifest.json" --final
```

`--final` 是**结构化检查**而不是密码学安全证明。保持一个 `assessment_manifest.json` 为中英唯一事实源；输出 `<安全规范化的被测算法名>-<短哈希>_security_assessment_report_zh.md` 和对应 `_en.md`（名称始终来自 `algorithm.name`），报告标题也含被测算法名。采用统一四章模板：第 1 章包含算法信息、问题总览、工具汇总和评估结论，第 2–4 章分别记录设计、证明和代码问题，并在问题详情中嵌入源码、命令、实测结果和证据。参数或测试未完成时可生成显著标注 `DRAFT` 的报告，但不能称最终评测。勿将报告模板或示例命令当成真实攻击证据。
