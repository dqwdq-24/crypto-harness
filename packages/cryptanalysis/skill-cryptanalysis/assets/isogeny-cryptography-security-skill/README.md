# isogeny-cryptography-security-skill / 同源密码安全评测

入口：[SKILL.md](SKILL.md)。按 SIDH/SIKE、CSIDH、SQIsign 或明确来源的 OTHER 构造分流；数学假设、攻击和工具**不能**从格密码直接移植。先读 [家族检查清单](references/family-checklist.md)。

报告采用统一的中英双语四章布局：第 1 章包含算法信息、问题总览、工具汇总和评估结论，第 2–4 章分别记录设计、形式化证明和代码问题。标题及文件名包含被测算法名称（名称经安全规范化并附短哈希以避免路径穿越/重名）；两个语言报告来自同一 `assessment_manifest.json`。生成器、结构验证器、源码落盘器、重复执行器和证据哈希工具在 [scripts/](scripts/)；[模板](assets/report-template-zh.md)及[英文模板](assets/report-template-en.md)说明章节布局。未满足门禁仍可输出显式 `DRAFT` 报告；**工具包不内置密码分析工具，也不假装已验证任何具体方案**。终审结构验证不能代替外部评估器、方案特定形式证明或人工密码分析复核。

```bash
python3 -m unittest discover -s skills/isogeny-cryptography-security-skill/tests -v
```
