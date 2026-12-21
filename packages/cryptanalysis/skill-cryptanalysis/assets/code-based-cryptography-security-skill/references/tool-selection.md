# Tool selection and readiness

The lattice skill's `lattice-estimator`, `fpylll`, and BKZ capabilities do not estimate generic coding hardness. This skill adds `cryptographic-estimators` (Python module `cryptographic_estimators`) as the default external estimator for applicable syndrome-decoding/ISD families. Pin the installed package version and record the exact input script and output. Its official project is https://github.com/Crypto-TII/CryptographicEstimators and its published Python package is `cryptographic-estimators`; inspect the installed API before writing a target script.

`estimate_binary_sd.py --memory-bound-log2 60` passes **60** to the estimator API, which compares log2 memory complexities. For large instances, `--include-algorithms Prange,Stern` bounds runtime while preserving exact source parameters. Mark this as partial attack-family coverage: the returned minimum is only the minimum of the selected attacks. A selected attack costing less than a claimed level is still a valid counterexample to that *estimated-cost claim*, but it is not a key-recovery exploit.

Additional capabilities:

- `sage`: finite-field, code-structure and reduced-instance algebra when the scheme needs it. It is not a substitute for full-parameter cost analysis.
- EasyCrypt or CryptoVerif: scheme-specific computational theorem obligations; Tamarin/ProVerif may support protocol aspects but do not alone prove computational IND-CCA2 or QROM security.
- `cppcheck`/`scan-build`/`semgrep`, compiler sanitizers, Valgrind, AFL++/libFuzzer: actual implementation checks. Availability is not execution.
- `dudect`-style timing harness or another measured side-channel setup: useful for implementation leakage claims. A statistically inconclusive result must be labeled as such; no standalone `dudect` command is assumed.

`ensure_security_tools.py --no-install` records availability. A separate `--prepare` run may install the Python estimator in a project-local virtualenv. `--prepare` is never part of a live assessment. Other missing dependencies may be prepared separately under an explicit project-local root; preserve their versions and logs. Do not claim a complete dimension while a required capability is unavailable or has not run on the target.
