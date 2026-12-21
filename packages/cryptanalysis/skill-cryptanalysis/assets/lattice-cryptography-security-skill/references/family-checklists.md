# Family-Specific Checklist

This skill is lattice-first. Apply the lattice sections by default. Other families are out of primary scope and should normally be handled by a different skill.

## Lattice signatures

Use `lattice-signature-checklist.md`. The mandatory priority tracks are key forgery/equivalent-key recovery, signature forgery, and concrete security strength.

## Lattice KEM/PKE

- Identify exact LWE/RLWE/MLWE/NTRU-style problem and dimensions.
- Reproduce primal, dual, hybrid and other applicable concrete attacks.
- Check secret/error distributions, modulus and compression/rounding conventions.
- Reproduce decryption-failure probability or failure bounds where relevant.
- Check ciphertext validation, implicit rejection and transform assumptions.
- Audit malformed ciphertext behavior, side channels and failure/reaction leakage.

## Non-lattice algorithms

State that the construction is outside the primary scope of this skill. Do not silently apply lattice estimators or lattice attack reasoning to a non-lattice construction.
