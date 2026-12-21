# HQC KEM Security Assessment Report

> This report assesses an identified version and parameter sets of the HQC code-based post-quantum key encapsulation mechanism, prioritizing target-key recovery, IND-CCA chosen-ciphertext attacks, and concrete security strength, alongside decoding failure rate (DFR), proof soundness, and implementation security. Every final finding must include executable reproduction code, repeated stability validation, and auditable evidence; reduced-instance tests must not be presented as full-parameter attacks.

**{DRAFT / PENDING VERIFICATION | FINAL}**

***

# 1. Algorithm Basic Information

| Item | Content |
| --- | --- |
| Algorithm ID |  |
| Algorithm Name |  |
| Algorithm Category (IND-CCA Notion) |  |
| Mathematical Basis (Hamming Quasi-Cyclic Code / Hardness Assumptions) |  |
| Algorithm Version |  |
| Parameter Sets (Hamming Quasi-Cyclic Parameters / DFR Targets) |  |
| Code Version |  |
| Commit ID (Sources and Hashes) |  |
| Assessment Date |  |

***

## Finding Overview

| Finding ID | Category | Finding Name | Attack Objective | Detection Tool | Detection Result | Severity | Reproduction Entry |
| :--- | :- | :--- | :--- | :--- | :--- | :--- | :--- |

## Tool Usage Summary

| Tool Name | Tool Version | Tool Category | Findings Detected | Corresponding Finding IDs | Overall Result |
| :--- | :--- | :--- | -----: | :----- | :--- |

## Assessment Conclusion

Summarize the risk level of each dimension (with rationale), the main findings, the main detection tools, and the assessment conclusion; use only Severe / High / Medium / Low, and mark Pending (assessment incomplete) until coverage and quality gates finish; a reduced instance, DFR estimate, or proof gap alone does not establish a full-parameter IND-CCA break.

# 2. Algorithm Design Security Findings and Detection Tools

## Detailed Design Finding Records

For each finding record the attack objective, code relation/assumption, decoding and ciphertext-validity conditions, DFR and impact where relevant, detection tool, detection result, attack complexity and cost unit, severity, complete reproduction code, repeated-run statistics, and evidence.

# 3. Formal Proof Security Findings and Detection Tools

## Detailed Formal-Proof Finding Records

For each finding record the IND-CCA theorem/game, code-based hardness assumption, reduction premises of the KEM transform (FO transform / implicit rejection), decoding-failure events and probability bounds, formal tool/model, affected conclusions, executable verifier/counterexample, and repeated validation. A proof gap does not itself demonstrate a practical attack.

# 4. Algorithm Code Security Findings and Detection Tools

## Detailed Code Finding Records

For each finding record the file/function/line numbers, affected real ciphertext-parsing or decapsulation path, problematic code, detection tool, detection result, impact, severity, remediation suggestion, local reproduction harness, and repeated validation.
