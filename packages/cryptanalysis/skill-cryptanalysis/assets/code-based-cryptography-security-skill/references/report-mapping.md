# Manifest to bilingual report

`assessment_manifest.json` is the single source of both `security_assessment_report_zh.md` and `security_assessment_report_en.md`. `render_report.py` marks the reports DRAFT unless `validate_manifest.py --final` passes.

| Manifest field | Report location |
|---|---|
| `algorithm`, `code_profile`, `priority_tracks` | Section 1.1: code structure, per-parameter classical/quantum cost and margin, attack objectives |
| `tool_execution` | Section 1.2: availability versus actual target execution |
| `criteria`, `query_bound` | Section 1.3: each security item from the PDF, including the 2^80 query ceiling |
| `findings.design`, `.proof`, `.code` | Sections 2–4: detailed findings and reproduction source |
| `ratings`, `conclusion` | Sections 5–6: risk assessment and conclusion |

All final user-facing prose is bilingual `{ "zh": "...", "en": "..." }`. A finding has reproduction source files, an entry command, expected and actual results, evidence paths, limitations, and a confirmed stability record. Severe/High findings also have independent cross-validation. `PENDING` means evaluation is incomplete, not a fifth severity level. The final report may claim a full-parameter attack only when the reproduction verifies it against the untouched target implementation or a source-faithful public algorithm.
