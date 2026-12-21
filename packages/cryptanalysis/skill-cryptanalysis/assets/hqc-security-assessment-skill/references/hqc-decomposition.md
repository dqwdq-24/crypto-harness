# HQC decomposition / 构造拆解

Do not assume one edition of HQC matches another. Pin specification date, parameter set and exact source anchors for every equation. HQC is **binary code based**, not MLWE/SIS. Record each quantity below for each set in `hqc_decomposition.md` and map to implementation variables/lines.

| Layer | Source-derived facts to record |
|---|---|
| Algebra | Ring `R=F_2[X]/(X^n-1)` or the source's actual representation; `n`, code dimension, vector/word ordering, multiplication/reversal conventions, cyclic shifts. |
| Public/secret | Secret fixed-weight vectors (usually `x,y`), public ring element `h`, public relation (often `s=x+h*y`, with source-defined order), weights `w`, seeding, canonical encodings, allowable weak keys and invertibility assumptions. |
| Encryption/PKE | Random ephemeral vectors (often `r1,r2,e`), exact weights/distributions; ciphertext components `u,v` and relations, encoded message/codeword, noise/error algebra, ciphertext randomness and serialization. Never import an equation from another version without checking the target. |
| Decoder | Concatenated outer/inner code definition and parameters, distance/radius, Reed–Solomon/Reed–Muller or version-specific alternatives; decoding algorithm, correction bound, tie-breaking and explicit failure behavior. |
| KEM | Keygen, encapsulation and decapsulation transcript; message/seed derivation, hash/XOF domain separation, KDF input, re-encryption check, constant-time comparison, implicit rejection/fallback secret, exact accepted/rejected output and secret-key storage. |
| Security model | IND-CPA/IND-CCA notion, query budget, random-oracle/QROM assumptions, QC syndrome-decoding / codeword-search assumption variant, proof and transform preconditions, claimed NIST level, classical/quantum metric, DFR and correctness bounds. |

Produce both graphs:

```text
secret seed -> fixed-weight x,y -> public s,h -> public-key encoding
message/randomness -> fixed-weight r1,r2,e -> ring equations + encoded codeword -> ciphertext u,v
ciphertext + secret x,y -> noisy word -> decoder -> candidate message -> re-encrypt/compare
    -> accept KDF or implicit-rejection KDF -> shared secret
```

```
attacker (public key, challenge ciphertext, allowed decapsulation oracle)
 -> key-recovery relation | ciphertext modification/decoder failure observation
 -> target-key equivalent decoder | IND-CCA distinguisher
```

Flag discrepancies between public specification, reference implementation and optimized path. Explicitly distinguish error vector weight from residual ciphertext noise after multiplication and from decoder capability; do not infer a DFR from weight alone. Keep exact source links/pages and code lines in `source_map.md`.
