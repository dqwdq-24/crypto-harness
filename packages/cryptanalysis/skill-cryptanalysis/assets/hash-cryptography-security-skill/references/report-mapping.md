# Lattice-style bilingual report mapping / 格密码同风格报告映射

The report structure is intentionally identical to the lattice skill's canonical Chinese/English layout, while the *assessment facts and attack models* are hash-signature-specific. Both languages render from the **same** case `assessment_manifest.json` and must not diverge in findings, rating or evidence. Never copy lattice equations or lattice-estimator results into a hash-based assessment.

Heading levels are fixed: the `# ` title line is the report family title only (`杂凑基后量子密码安全评测报告` / `Hash-Based Post-Quantum Security Assessment Report`, no algorithm name and no dash suffix), followed by the `**DRAFT / 待验证**` or `**FINAL**` status line; each numbered main section is `# N.`, each numbered subsection is `## N.M`, and each per-finding detail heading is `### {id}`. Exactly five `---` rules appear: after the intro/status block, at the end of section 1, at the end of section 2, at the end of section 3, and immediately before section 6 (there is none between sections 4 and 5).

| No. | 中文标题 | English title | Input |
| --- | --- | --- | --- |
| 1 | 算法基本信息 | Algorithm Information | `algorithm`, `sources`, `parameter_sets`, three priority-track `campaigns`, `tool_execution` |
| 2 | 算法设计安全问题及检测工具 | Algorithm Design Security Findings and Tools | `DESIGN-*` summaries and full details |
| 3 | 形式化证明问题及检测工具 | Formal-Proof Findings and Tools | `PROOF-*` summaries and full details |
| 4 | 算法代码安全问题及检测工具 | Implementation Security Findings and Tools | `CODE-*` summaries and full details |
| 5 | 风险等级评定 | Risk-Level Assessment | `ratings`, coverage and PENDING status |
| 6 | 评测结论 | Assessment Conclusion | bilingual `conclusion`, evidence integrity and limitations |

Priority-track labels: `KEY_FORGERY` = 密钥伪造／等价签名密钥／密钥恢复; `SIGNATURE_FORGERY` = 签名伪造; `SECURITY_STRENGTH` = 具体安全强度. A final finding's detailed section embeds *all* executable reproduction source, command, expected/actual result, repeat-run summary, limitations and independent validation where required. `PENDING` renders as 暂不评级（评测未完成）; incomplete reports visibly say `DRAFT / 待验证`, not `FINAL`.

The algorithm's verified `algorithm.name` is the safe filename stem `<algorithm-name>_security_assessment_report_zh.md` and `<algorithm-name>_security_assessment_report_en.md`, and is the value shown in the section 1 basic-information table; it is never placed on the title line. The safe stem may normalize whitespace/filename-dangerous characters but must remain recognizably the assessed name; reject empty, path-traversal or collision-prone names. For instance `SLH-DSA` generates `SLH-DSA_security_assessment_report_zh.md` and its `_en.md` sibling. The algorithm name is *not* a generic report filename, and the parameter-set name is not substituted for it.
