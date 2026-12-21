# Prepared Tools and Execution Gates

## 1. Separate preparation from assessment

The operator prepares and verifies one shared tool root before starting Codex assessment jobs. `ATTICE_TOOL_ROOT` identifies this root. Before assessment, run `scripts/ensure_security_tools.py --prepare` with `ATTICE_PREPARATION_STAGE=1` in a separate preparation process; the PQAgent queue provides `scripts/prepare_lattice_security_tools.py --install-missing` for this. Assessment sessions cannot invoke preparation mode. Installation is restricted to the allow-listed sources in `scripts/tool_registry.py` and must not use apt, brew, sudo, home caches, or system-wide targets. Preserve commands, versions, commits, SHA-256 values, exit codes, and diagnostics in preparation evidence.

Each assessment runs `scripts/ensure_security_tools.py --no-install --tool-root "$ATTICE_TOOL_ROOT"` to record the prepared inventory. The script is read-only by default. Set `ATTICE_TOOLS_PREPARED_ONLY=1` for assessment workers to reject `--prepare`. Assessment jobs must not download, install, update, or repair shared tools. If a required tool is unavailable or fails to run, record `BLOCKED`, keep the affected coverage `PARTIAL`, and the rating `PENDING`; repair the shared environment in a separate preparation run before retrying.

Assessment cases, logs, evidence, reproductions, and reports remain under `<project>/.attice/cases/`; the project-local Skill lives under `<project>/.codex/skills/...`. Tool availability alone never counts as scheme-specific execution.

## 2. Baseline lattice-signature capabilities

For a source-backed lattice signature assessment, prepare and verify:

- `lattice_estimation`: public external lattice estimator, normally `malb/lattice-estimator` executed under SageMath;
- `lattice_reduction`: `fpylll` or `fplll`;
- `formal_computational`: EasyCrypt or CryptoVerif when a computational theorem/reduction is claimed;
- `static_analysis`: scan-build, cppcheck, or Semgrep;
- `sanitizers`: Clang/GCC with ASan/UBSan/MSan as applicable;
- `dynamic_analysis`: Valgrind/Memcheck when compatible;
- `fuzzing`: AFL++ or libFuzzer with a scheme-specific harness.

The final manifest must contain a scheme-specific execution record and evidence for each required capability.

## 3. Formal-verification requirements

Smoke tests establish only that a tool is runnable. When a theorem/reduction is claimed, translate a source-derived critical obligation into a supported formal tool, execute it, preserve the model and full output, repeat deterministic runs at least twice, and record axiomatized assumptions. Manual proof reading alone cannot satisfy `formal_computational`.

## 4. Security-strength requirements

To mark `SECURITY_STRENGTH` complete, execute a public external estimator on source-derived parameters. Preserve its commit/version, Sage version, attack family, cost model, exact input, and raw output. A self-written estimator is only a secondary cross-check.

## 5. Code-assessment requirements

For C/C++ implementations, `code=COMPLETE` requires actual static-analysis, sanitizer/dynamic-analysis, and fuzzing evidence. Compiler warnings, KATs, and source inspection alone do not satisfy these capabilities. Record incompatibility and keep coverage partial if the prepared tool cannot run; arrange repairs in the preparation stage.
