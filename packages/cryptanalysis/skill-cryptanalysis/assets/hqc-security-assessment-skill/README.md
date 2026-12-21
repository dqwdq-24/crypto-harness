# HQC security assessment skill / HQC 安全评估 Skill

A project-local, code-based KEM assessment workflow modeled on the **evidence and reporting discipline** of the lattice-security skill, but using HQC-specific decoding/IND-CCA/DFR attack models rather than lattice or signature models. Read [SKILL.md](SKILL.md) first. The package contains source-backed checklists, intake/manifest/reproduction/validation/report tools and smoke tests; it **does not itself certify HQC or supply an HQC attack**.

```bash
python3 -m unittest discover -s skills/hqc-security-assessment-skill/tests -v
python3 skills/hqc-security-assessment-skill/scripts/init_assessment.py --help
```

For an actual assessment, provide a versioned HQC specification/implementation and follow the commands in [SKILL.md](SKILL.md). Without a pinned external code-based estimator and source-derived executed evidence, final validation intentionally leaves results `PENDING`.
