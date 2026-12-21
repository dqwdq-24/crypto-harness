# Mapping of public-key evaluation criteria, section 1 (security)

Source: `skills/pqagent-performance/references/公钥密码算法评估准则.pdf`, page 1, section 1. Its printed `2^80` superscript may be flattened to `280` by PDF text extraction. Record the source PDF SHA-256 in each case: `ec250be61b5db6019d07a1c139a82ecaf59187c76d2d1a997cd39e6fd2cc0ed5`.

| PDF item | Manifest criterion | Minimum assessment evidence |
|---|---|---|
| 1(1) theory: signatures EUF-CMA or SUF-CMA | `criteria.theoretical_security` | Exact game, target key/message conditions, query model, theorem or absence, reduction assumptions and loss, source anchors; proof-tool result when a proof is claimed. |
| 1(1) theory: KEM IND-CCA2 | `criteria.theoretical_security` | Encapsulation/decapsulation algorithms, challenge and forbidden-query rules, CCA transform, implicit rejection, decryption-failure term, actual proof scope. |
| 1(1) theory: KEX in an appropriate CK/CK+/eCK/eCK-PFS model | `criteria.theoretical_security` | Session/authentication model, partner and freshness definitions, allowed reveal/corrupt queries, transcript binding and proof scope. |
| 1(2) concrete classical/quantum strength and margin | `criteria.concrete_security` and `code_profile.parameter_profiles[].security_strength` | Per-parameter source values, applicable generic and structural attack costs, comparable units, minimum classical/quantum cost, claimed level, margin, memory and success probability. Query ceiling `2^80` for signing/decapsulation when applicable; show query/target adjustment rather than subtracting 80 bits blindly. |
| 1(3) side channels | `criteria.side_channel` | Code path, secret classes, timing/cache/power/fault threat model, static review plus actual measurements or explicit unmeasured limitation. No detected leakage is not proof of resistance. |
| 1(3) (perfect) forward secrecy | `criteria.forward_secrecy` | KEX session-key compromise experiment and allowed long-term/ephemeral exposures; KEM/SIG may be `NOT_APPLICABLE` with reason. |
| 1(3) multi-key attacks | `criteria.multi_key` | Number of keys/targets, shared-structure or seed interactions, multi-target cost adjustment and evidence. |
| 1(3) (temporary) key reuse | `criteria.key_reuse` | Reused long-term or ephemeral keys, seeds, nonces, ciphertexts and session state as relevant; proof and implementation behavior. |

Every criterion has `status` (`PENDING`, `COMPLETE`, or justified `NOT_APPLICABLE`), bilingual `conclusion`, `evidence_files`, and `source_anchors`. `COMPLETE` means the stated checks were performed, not that the algorithm is secure. The report displays these rows, including unresolved ones.

Sections 2 and 3 of the PDF concern performance and algorithm features. This security skill must not manufacture speed, memory, hardware, innovation, or compatibility results; link a separate performance report if one exists.
