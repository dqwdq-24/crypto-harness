# Synchronized report mapping / 双语报告映射

Use one `assessment_manifest.json` for both languages; do not edit either generated report independently. `assets/report-template-zh.md` and `assets/report-template-en.md` are the HQC-specific editorial templates. **Use the shared four top-level chapter headings in each language**; section 1 carries the global summaries and conclusion, while sections 2–4 carry the three finding dimensions. The crosswalk below is keyed to the shared report sections, not to lattice assumptions or signature objectives.

| Number | Chinese HQC heading | English HQC heading | HQC manifest content / required role |
| --- | --- | --- | --- |
| 1 | 算法基本信息、问题总览、工具汇总与评估结论 | Algorithm information, finding overview, tool summary and assessment conclusion | `algorithm`, parameter sets, priority tracks, DFR, tool runs, ratings and bilingual conclusion. |
| 2 | 算法设计安全问题及检测工具 | Algorithm Design Security Findings and Tools | Design dimension, including decoding failures, ciphertext behavior and code-based costs; `DESIGN-*` details. |
| 3 | 形式化证明问题及检测工具 | Formal-Proof Findings and Tools | Claimed IND-CCA theorem, code-based assumptions, KEM transform and DFR reduction premises; `PROOF-*` details. |
| 4 | 算法代码安全问题及检测工具 | Implementation Security Findings and Tools | Real encapsulation/decapsulation, parser, decoder and implicit-rejection scope; `CODE-*` details. |

Every finding appears in its category's summary **and** detailed record. Detail includes exact source anchor, attacker model, **complete executable/verifier-consumable reproduction source**, command, expected/observed result, full-parameter or reduced-instance scope, repeated-run statistics, independent cross-validation for Severe/High, and evidence paths. Negative/no-finding campaigns also need repeated-execution summaries and explicit bounds; absence of findings is not proof of security. Reports with incomplete coverage are **DRAFT / 草稿**, with affected ratings `PENDING`. Keep classical and quantum cost models distinct; never report an unqualified bit-security figure. No signing/verification security goal or lattice hardness model belongs in an HQC KEM report.

The HQC `scripts/render_report.py` renderer emits this four-chapter layout directly from the case manifest. Verify rendered headings against both templates after each renderer change; the templates are editorial guidance, while generated reports remain the manifest-derived output.
