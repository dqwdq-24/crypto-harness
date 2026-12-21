# 中英四章报告契约 / Four-section bilingual report contract

`render_report.py` 从唯一 `assessment_manifest.json` 渲染相同名称、参数、路由、游戏、发现 ID 的中文/英文四章报告。输出文件名 `<safe-name>_security_assessment_report_{zh,en}.md`。报告标题行只有家族标题（`后量子密钥交换安全评测报告` / `Post-Quantum Key Exchange Security Assessment Report`），编号主章节为一级标题 `# N.`，逐条发现详情为三级标题 `### {发现编号}`；第 1 章包含算法信息、问题总览、工具汇总和评估结论，第 2–4 章分别包含设计、证明和代码问题。草稿/终稿状态放在标题下方的独立 `**…**` 状态行。五条 `***` 分隔线分别位于状态行之后、第 1 章基本信息之后以及第 2、3、4 章之前。`--force` 仅允许覆盖已有报告，**不能**越过 FINAL 门禁。先生成报告并检查实际输出/双语语义，再审核所有来源锚点；结构门禁不等于实测密码学结论。

| 章节 / Section | 内容 / Content |
| --- | --- |
| 1 | 算法基本信息、问题总览、工具使用汇总与评估结论 / Algorithm basics, finding overview, tool summary and conclusion | `algorithm`, routes, games, DFR, findings, tools, ratings and bilingual conclusion. |
| 2 | 设计维度 / Design dimension | `DESIGN-*` summaries and detailed records with target game, anchors, reproduction, stability and evidence. |
| 3 | 形式化证明维度 / Formal-proof dimension | `PROOF-*` summaries and detailed records with theorem, model, verifier or counterexample evidence. |
| 4 | 代码实现维度 / Implementation dimension | `CODE-*` summaries and detailed records with source location, harness, repeated runs and independent checks. |

每个发现的详情直接内嵌已校验 SHA-256 的**完整 UTF-8 复现源码（限 256 KiB）**，以及原始来源锚点、游戏、双语影响及局限、精确 argv 命令、预期和实际结果、作用范围、稳定性记录与独立确认的引用。超过大小限制、不存在或非 UTF-8 复现文件不能通过 FINAL；草稿清楚显示 PENDING，且不展示未经核实的自报严重程度与自报工具字段。不将缩小参数、形式模型、估计器复现、实现 harness 的结果冒称为真实全参数目标会话/密文成功。对 hybrid 交代组合模型前提，对 AKE 交代 freshness/伙伴/腐化时序，对 KEM 交代 IND-CCA 精确禁问边界，对每条路由交代诚实 DFR 与主动失败的区别。

报告逐字展现 manifest 数据和附带证据索引，不能自动证实估计器独立性、证明有效性、原始目标代码未修改、侧信道结论或人工签署的真实性；这些需要方案特定的外部核查。缺资料或实验时维持草稿，不生成杜撰的安全等级。
