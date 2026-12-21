# Starting points; not a substitute for the assessed source package

This list covers **legacy UOV-specific** starting points. For Rainbow, MAYO, HFE/GeMSS, MQ-identification and scheme-specific multivariate KEM/PKE primary starting points, see `multivariate-profiles.md`. Never infer applicability from a shared multivariate label.

Use the **exact target version** supplied by the user as primary evidence, record its SHA-256 and check its claims directly. URLs below identify possible primary literature and official status; their **full text and exact parameter claims have NOT been verified for this skill package**. Retrieve, read and pin the applicable documents before using specific figures, asymptotic expressions, algorithms, or page references.

1. [NIST PQC Digital Signatures Round-2 UOV submission specification](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/round-2/spec-files/uov-spec-round2-web.pdf): canonical starting point for the submitted version, not necessarily the user's current branch.
2. [NIST IR 8610 (2026), Round-2 status](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8610.pdf): consult for later security developments and version-specific wedge-product caveats; do not copy any category-1 figure without checking its conditions and subsequent parameter revisions.
3. [Beullens, Improved Cryptanalysis of UOV and Rainbow (EUROCRYPT 2021)](https://www.iacr.org/archive/eurocrypt2021/126960217/126960217.pdf): distinguish UOV from Rainbow results and applicability conditions.
4. [Wedges, Oil, and Vinegar (2025)](https://eprint.iacr.org/2025/1143.pdf): exterior-algebra/wedge-product line merits a **separate** security-strength campaign.
5. [New Security Analysis for UOV, NIST Fifth PQC Conference (2024)](https://csrc.nist.gov/csrc/media/Events/2024/fifth-pqc-standardization-conference/documents/papers/new-security-analysis-for-uov.pdf): beware discussion of compact-key **variants**, which may not transfer to plain UOV.
6. [NIST UOV presentation (2025)](https://csrc.nist.gov/csrc/media/presentations/2025/uo-unbalanced-oil-and-vinegar/uov-ding_1.2.pdf): secondary explanation; do not substitute slides for target specification or executable estimates.
7. [One vector to rule them all: Key recovery from one vector in UOV schemes (2023)](https://eprint.iacr.org/2023/1131.pdf): candidate key-recovery literature; verify target applicability and do not relabel as direct forgery.
8. [Revisiting the Security of Salted UOV Signature](https://doi.org/10.1007/978-3-031-22912-1_31): candidate salted-signature/SUF background; specific attack claims require full-text verification.
9. [Security Analysis on UOV Families with Odd Characteristics: Using Symmetric Algebra (2025)](https://eprint.iacr.org/2025/1137.pdf): candidate odd-characteristic family; confirm source assumptions before adding security exponents.

Search results, abstracts and slides do not validate exact theorem or parameter numbers. Never present a literature attack against a different version or variant as a demonstrated break of the assessed target.
