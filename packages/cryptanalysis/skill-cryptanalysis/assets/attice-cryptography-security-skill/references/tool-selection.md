# Tool Selection for Lattice Security Assessment

Prefer the smallest tool set that directly answers the attack objective.

## Concrete lattice security

- `lattice-estimator` / maintained LWE-estimator compatible tooling: MLWE/LWE primal, dual, hybrid and related concrete-cost reproduction. Pin commit/version.
- SageMath: exact ring/module arithmetic, reduced-instance algebra, distribution checks and custom attack harnesses.
- `fpylll` / `fplll`: LLL/BKZ experiments and reduced-instance short-vector experiments. Do not treat one BKZ run as a complete full-parameter security estimate.
- scheme-provided parameter scripts: use when available, but independently audit formulas and assumptions.
- Python: deterministic wrappers, transcript checks, challenge entropy calculations, parser/encoding corpus generation and report reproducibility.

## Key/signature forgery reproduction

- Use the scheme's own reference keygen/sign/verify code as the acceptance oracle where practical.
- Build standalone harnesses that link only the required reference files and print deterministic pass/fail evidence.
- For reduced structural attacks, use SageMath/fpylll and record why full parameters are infeasible.
- For full verifier-bypass or malformed-signature findings, include the exact crafted input and verifier command/harness.

## Formal verification

- EasyCrypt: computational game-hopping and EUF reductions when suitable.
- CryptoVerif: computational protocol/game transformations when suitable.
- Isabelle/qRHL or Rocq/Coq/SSProve: mathematical/probabilistic obligations and quantum-relational reasoning where the model fits.
- Tamarin/ProVerif: only for symbolic/state properties; do not use them as proof of lattice hardness.

## Implementation security

- clang/gcc strong warnings, clang static analyzer, cppcheck/CodeQL/semgrep when available.
- ASan/UBSan/MSan as supported.
- Valgrind/Memcheck.
- libFuzzer/AFL++ for key/signature parsing and verification.
- dudect/ctgrind or architecture-specific timing harnesses for secret-dependent timing.
- objdump/llvm-objdump when compiler transformation matters.

Tools must be installed and verified in a separate preparation stage using `scripts/ensure_security_tools.py --prepare`. Assessment sessions only check the shared prepared root with `--no-install` and execute available tools. A missing required tool is `BLOCKED`; coverage stays `PARTIAL` and rating stays `PENDING`. See `references/tool-installation.md`.

A self-written estimator is a secondary cross-check, not the sole primary security-strength tool. For final security-strength coverage, execute a public external lattice estimator or established lattice-analysis tool. For claimed computational reductions, execute EasyCrypt or CryptoVerif (or another source-appropriate computational verifier) on a scheme-specific formalization; smoke tests and manual proof reading do not count as formal-proof completion.
