# Hash-based post-quantum signature security assessment / 杂凑基后量子签名安全评测

Project-local `hash-cryptography-security-skill`, matching the lattice assessment skill's naming style and four-section Chinese/English report format. Supports source-derived assessments of stateful XMSS/LMS-HSS and stateless SPHINCS+/SLH-DSA; it does **not** claim any algorithm is secure without evidence. Reports are named for the assessed algorithm, e.g. `SLH-DSA_security_assessment_report_zh.md` and `_en.md`.

Read [SKILL.md](SKILL.md) first. Provide a versioned target specification/implementation and the verified scheme name. All evaluations require original-source anchors, reproduced priority campaigns, external scheme-appropriate security analysis, repeated stability checks and applicable proof/code executions. An incomplete run yields only clearly marked DRAFT reports.

```bash
python3 -m unittest discover -s skills/hash-cryptography-security-skill/tests -v
python3 skills/hash-cryptography-security-skill/scripts/init_assessment.py --help
```
