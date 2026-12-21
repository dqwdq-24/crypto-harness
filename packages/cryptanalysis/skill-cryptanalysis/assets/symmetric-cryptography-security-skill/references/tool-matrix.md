# Kali Linux/Docker tool matrix

Pin a `kali-rolling` base image by digest and record tool versions in `tooling.json`. The following is a capability map, not permission to claim a result merely because a package is installed.

| Capability | Suggested tool | Use | Evidence requirement |
|---|---|---|---|
| Build and correctness | GCC/Clang, CMake/Make, OpenSSL, known-answer vectors | compile and compare outputs | compiler/version, flags, source and binary hashes |
| Memory and undefined behavior | ASan, UBSan, MSan where supported, Valgrind | malformed lengths, state errors, OOB, UAF | instrumented command and failing input |
| Fuzzing | libFuzzer or AFL++ | parser, mode state, error and length paths | seed corpus, duration/execs, crash hash, reproducer |
| Constant time | dudect, ctgrind/Valgrind, compiler IR review | secret-dependent timing/control flow | sample counts, CPU/container metadata, statistical output |
| Differential testing | OpenSSL, Botan, libsodium, reference vectors | implementation divergence | exact provider/version and input corpus |
| Symbolic/algebraic | SageMath, Boolector/Z3 as needed | reduced-round equations, counterexamples | source-derived model and solver version |
| Fault/side channel | ChipWhisperer or local fault harness only when hardware is supplied | fault model and leakage | hardware identity, trace count, trigger and raw traces |
| Cryptanalytic estimates | pinned specialist estimator or a cited executable implementation | key search, differential/linear or AEAD bounds | parameter file, commit/version, cost metric and output |

## Requested framework mapping

| Tool/framework | Primary use | Applicable scene | Required qualification |
|---|---|---|---|
| SageMath | finite-field/algebraic computation and automation | differential/linear/integral characteristic checks, polynomial systems, S-box analysis | preserve the source-derived model, equations, version, and solver output |
| CLAASP | automated symmetric-primitive analysis | MILP/SAT-style differential, linear, algebraic, and statistical search | install and pin the actual package/commit; a found characteristic is not key recovery until validated |
| TeSCaSE | side-channel analysis testbench | authorized AES CPA and trace analysis | use only supplied/authorized traces or hardware; preserve trace hashes, leakage model, and sample count |
| gem5 | system/microarchitecture simulation | cache and hardware leakage modeling | bind the simulated CPU/configuration to the supplied implementation; simulation is not a physical measurement |
| crypto-condor | conformance and correctness | NIST vectors, API behavior, serialization and mode checks | record algorithm/profile/version and all failing vectors; conformance is not a security proof |
| MILP/SAT/Z3 | characteristic and constraint search | automated differential/linear/integral or algebraic hypotheses | retain constraints, objective, solver version, and reduced-round/parameter boundary |

TeSCaSE, gem5, and fault-injection tools may require external traces, hardware, or a separately prepared image. If those inputs are absent, mark the dimension `BLOCKED`; do not create synthetic data and call it a measurement.

Do not replace a missing specialist estimator with an unvalidated hand-written number. A local script can cross-check arithmetic but must be labeled supporting evidence. If a capability cannot run in Docker, mark it `BLOCKED` and preserve the failed smoke-test output.

## Kali container baseline

The assessment container should be non-privileged, network-disabled after dependencies are built, and supplied only the case directory and read-only source input. Capture `uname -a`, `/etc/os-release`, CPU flags visible to the container, compiler versions, image digest, and environment variables affecting crypto dispatch. Do not use host package state as evidence. Kali package availability changes over time; every optional framework must pass a versioned smoke test or be recorded as unavailable.
