---
name: symmetric-cryptography-security-skill
description: Assess AES, SM4, ChaCha20, symmetric modes, and implementations with reproducible Kali Linux Docker evidence, cryptanalytic attack routes, concrete security estimates, executable reproductions, and risk-ranked remediation. Use for source-backed reviews of primitive structure, mode misuse, side channels, faults, and crypto APIs; do not use for performance-only benchmarking or unrelated public-key algorithms.
---

# Symmetric Cryptography Security Assessment

## Host integration

This package is host-neutral. Codex and OpenCode load this same `SKILL.md`; DeepSeek
is supported as the model provider behind either shell-capable host. Do not fork the
assessment workflow for a provider or UI. Read the relevant adapter guide under
`integrations/` before installation:

- `integrations/codex/README.md` for project-local Codex installation;
- `integrations/opencode/README.md` for native OpenCode skills and optional wrappers;
- `integrations/deepseek/README.md` for DeepSeek Harness operation and its execution limits;
- `integrations/compatibility-matrix.md` for capability and final-assessment gates.

The active project is the default writable root. Keep generated cases, logs, reports,
and managed tools under that project; provider credentials belong to the host and must
never be written into this package or an assessment manifest.

## Goal, attack objective, and evidence standard

Produce a source-backed, reproducible assessment of the supplied symmetric algorithm or construction. The scope may include the primitive (AES, SM4, ChaCha20 or another named primitive), a mode (GCM, CCM, CBC, CTR, XTS, OCB, SIV, etc.), an AEAD construction, protocol glue, and the implementation. Keep these layers separate in the report:

1. **Design/cryptanalysis:** distinguish a break of the full claimed parameters from reduced-round, reduced-size, related-key, distinguishability, or academic results.
2. **Mode and composition:** check nonce/IV uniqueness, authentication coverage, tag handling, padding, ciphertext ordering, domain separation, misuse resistance, and key/nonce lifecycle.
3. **Implementation:** exercise the supplied code path for parsing, length arithmetic, constant-time behavior, memory safety, error handling, RNG failures, and provider/API boundary issues.
4. **Deployment/configuration:** record library versions, CPU features, compiler flags, protocol settings, and operational assumptions; do not silently generalize a library finding to the primitive.

Never invent measurements, tool output, attack success, or security bits. A claim is **EXECUTED** only when the command ran in the assessment container and its raw output, exit status, hashes, environment fingerprint, and source inputs are preserved. Otherwise use **PLANNED**, **BLOCKED**, **THEORETICAL**, or **NOT_ESTABLISHED**. A toy or reduced instance is structural evidence only and must not be presented as a full-parameter break.

The primary cryptanalytic objective is to reduce the work needed to recover the secret key below exhaustive search for the stated key space. Do not force every attack into key recovery: a distinguisher, plaintext-recovery path, existential forgery, nonce-misuse break, side-channel leak, or fault attack can violate the claimed security goal without recovering the key. Report its exact security game and compare its work factor with the appropriate brute-force baseline (`2^k` classical, or the stated quantum model), including data, memory, success probability, and query limits.

Use exactly four risk levels: `Severe`/`严重`, `High`/`高`, `Medium`/`中`, `Low`/`低`. Use `PENDING` for the overall assessment while required coverage or tool availability is incomplete.

## Threat-model order and attack families

Use this default ordering when planning coverage: ciphertext-only -> known-plaintext -> chosen-plaintext -> chosen-ciphertext -> related-key -> physical access. It is a planning ladder, not a claim that every stronger model dominates every remote side-channel or protocol model. Record the minimum capabilities actually required by each route.

The attack summary in [attack-playbook.md](references/attack-playbook.md) is mandatory input. It separates generic search/MITM, differential and linear statistics, truncated/impossible/boomerang/rectangle/multiple-linear/zero-correlation variants, algebraic/interpolation/Gröbner/XL, integral and higher-order differential, slide and biclique structure attacks, related-key attacks, timing/cache/SPA/DPA/CPA/EMA side channels, and DFA/fault injection. Use MILP/SAT/SageMath to search or validate characteristics when the model is faithful to the supplied primitive; do not treat an automated characteristic search as a key-recovery result by itself.

## Required workflow

Read the relevant references before issuing findings:

- [assessment-scope.md](references/assessment-scope.md) for intake, boundaries, and status rules.
- [tool-matrix.md](references/tool-matrix.md) for Docker images, pinned tools, and capability mapping.
- [attack-playbook.md](references/attack-playbook.md) for primitive, mode, misuse, and implementation test tracks.
- [theoretical-foundations.md](references/theoretical-foundations.md) for probability/information theory, finite fields, ARX, and complexity-cost interpretation.
- [report-schema.md](references/report-schema.md) for the manifest and Chinese/English report contract.
- [assessment-report-template.md](references/assessment-report-template.md) for the Markdown output layout: algorithm basic information plus four chapters.
- [reproduction-patterns.md](references/reproduction-patterns.md) for executable finding bundles and stability requirements.

### 0. Intake and case creation

Work from a new case directory under the selected project. Record absolute input paths and SHA-256 hashes for every specification, source archive, binary, parameter file, test vector, and configuration. Inventory source and build metadata before modifying or compiling anything. Identify the exact primitive, key sizes, rounds, mode, tag length, nonce/IV rules, claimed security notion, target threat model, and whether hardware acceleration is in scope.

Use the bundled helpers relative to this skill directory (do not assume a fixed home
directory installation path):

```bash
SKILL_ROOT=/path/to/project/.codex/skills/symmetric-cryptography-security-skill
python3 "$SKILL_ROOT/scripts/init_case.py" --input /absolute/path/to/source-or-spec --output /absolute/path/to/case
python3 "$SKILL_ROOT/scripts/check_docker.py" --case-dir /absolute/path/to/case --image pqagent-security:2026.10.14
python3 "$SKILL_ROOT/scripts/check_toolchain.py" --image pqagent-security:2026.10.14 --case-dir /absolute/path/to/case
```

The Docker check must pass before execution-backed claims. Use the supplied Dockerfile/compose recipe or an equivalent pinned Linux image. Do not install tools on the host or during an assessment run. If Docker is unavailable, continue source/theory review but mark all execution-dependent dimensions `BLOCKED/PENDING`.

### 1. Build a construction map

Create `source_map.md` and `construction_map.md` before attack testing. Map source locations for key setup, round function, constants, S-box/ARX operations, subkey schedule, block/stream boundaries, counter construction, nonce/IV processing, padding, authentication/hash (GHASH, Poly1305, CBC-MAC, etc.), tag comparison, serialization, error paths, and RNG/DRBG calls. For each mode document:

- security goal and exact claimed notion (PRP/PRF, IND-CPA, INT-CTXT, IND-CCA, misuse resistance, multi-user or multi-target scope);
- key, nonce/IV, counter, block, tag, and plaintext length domains;
- uniqueness, unpredictability, or determinism requirements;
- associated-data coverage and encoding;
- forgery/verification failure behavior and oracle exposure;
- maximum invocation/message limits and rekey policy.

Write an attack-surface table linking every later hypothesis to a source line, equation, or configuration field. Separate a mathematical issue from a coding issue even when they share a symptom.

### 2. Prepare and verify the Kali Linux Docker toolchain

Pin the Kali Linux image digest and tool versions in `tooling.json`. Build [docker/Dockerfile](docker/Dockerfile) with a digest-pinned `kali-rolling` base and use [docker/compose.yaml](docker/compose.yaml) with dropped capabilities, read-only root filesystem, no network during assessment, a read-only source mount, and a writable case mount. The minimum profile contains a compiler/build toolchain, OpenSSL and/or a standards implementation, Python 3, `pytest`/property testing, sanitizers, Valgrind, AFL++ or libFuzzer, `ctgrind`/Dudect where applicable, and a cryptanalytic tool selected from the matrix. Add SageMath, CLAASP, TeSCaSE, gem5, crypto-condor, Ghidra/radare2, or specialist differential/fault tools only when justified by the construction and verified in the container. Record unavailable capabilities instead of substituting an unvalidated script.

Run the tool smoke tests and save commands and outputs. A tool's presence is not evidence that a test ran. For every test preserve seed, iteration count, compiler flags, CPU feature flags, container digest, source/binary hashes, command, exit code, duration, stdout/stderr paths, and output hash. Never overwrite contradictory or failed runs.

### 3. Cryptanalytic and security-strength tracks

Select tests from [attack-playbook.md](references/attack-playbook.md) based on the construction map. At minimum assess:

- full-round primitive status and published attacks relevant to the exact key size and round count;
- reduced-round or reduced-key experiments only as clearly labeled structural evidence;
- brute-force/key-search cost with classical and quantum (Grover-style) assumptions stated separately;
- differential, linear, integral, impossible differential, meet-in-the-middle, algebraic, related-key, slide, rotational, and invariant-subspace attacks where applicable;
- AEAD forgery bounds, tag guessing, GHASH/Poly1305 misuse, nonce reuse, counter wrap, and multi-user/query degradation;
- mode-specific padding oracles, ciphertext malleability, replay/reordering, truncation, XTS tweak/key separation, and deterministic/misuse-resistant claims;
- implementation leakage, faults, memory safety, integer overflow, length truncation, parser differentials, and invalid-key/nonce handling.

For every candidate attack state attacker capabilities, equations or distinguisher, data/query/time/memory assumptions, success probability, exact target, and what remains unbroken. Security strength must name the cost metric, parameter inputs, tool/version, and source-derived constants. A literature citation alone is not an executed result.

### 4. Reproduce and validate each finding

Every finding must include an executable reproduction artifact, exact entry command, expected and actual result, source/binary/configuration hashes, evidence paths, and a status. Repeat deterministic tests at least three times; repeat stochastic attacks with recorded seeds and enough independent trials to support the stated confidence. `Severe` and `High` findings require an independent second implementation, checker, or method. A failed reproduction downgrades the claim to `NOT_ESTABLISHED` or `BLOCKED`; do not keep the original severity by narrative alone.

Use loop reasoning for every stability claim. Before the first run, define the security-relevant
invariant, the variables that may change, the stop condition, and a maximum iteration count.
For each loop iteration record a run id, hypothesis, exact command, input/source hashes,
observation, difference from the previous iteration, and the next decision. Change one
controlled variable at a time when diagnosing disagreement; never silently discard a failed
run. Continue until the deterministic criterion (at least three matching clean runs) or the
declared stochastic criterion is met. If the loop reaches its limit, oscillates, or produces
contradictory evidence, set the result to `UNSTABLE`, `NOT_ESTABLISHED`, or `BLOCKED` rather
than forcing a stable conclusion. Record concise hypotheses and decisions only; do not treat
private chain-of-thought as evidence.

The reproduction must exercise the real supplied implementation when the finding is implementation-specific. For design findings, use a standards test vector, a mathematically faithful harness, or a pinned external estimator. Report the mathematical description: variables, equations, oracle/observation model, reduction assumptions, and why the observed result implies the stated security impact. Include remediation that identifies the exact invariant or API contract to enforce and a regression test that would detect recurrence.

### 5. Report and acceptance

Generate one `assessment_manifest.json` and synchronized Chinese/English reports from it. The manifest is the source of truth; do not hand-edit only one language. Include scope, environment, coverage matrix, claims, findings, severity, attack route, equations, reproduction, stability, limitations, and remediation. Distinguish `DEMONSTRATED`, `PLAUSIBLE`, `THEORETICAL`, `NOT_ESTABLISHED`, and `BLOCKED` in each dimension. Do not issue an overall “secure” certification when any required capability is pending.

Before delivery, run `python3 "$SKILL_ROOT/scripts/validate_manifest.py" --case-dir /absolute/path/to/case` and a clean-container rerun of all claimed reproductions. The final report must list untested surfaces and missing prerequisites, not hide them in prose. Keep raw logs and container metadata with the case so another reviewer can repeat the result.

## Safety and scope boundaries

Only test code, binaries, and endpoints explicitly supplied or authorized by the user, inside the isolated local container. Do not attack third-party services or production keys. Do not publish secret material; redact secrets while retaining enough hashes and metadata to identify the input. Do not “fix” source before recording the original behavior; put patches and recommendations in remediation artifacts.


## Packaged container execution contract
This release is already running inside a Kali-derived Docker image. Run assessment commands directly here, without nested Docker. The adapted check_docker/check_toolchain scripts record current-container evidence and actual capabilities. API mode has network access for the model and is NOT an offline sandbox. For strict offline tool execution the operator must launch `docker run --network none` externally. Do not claim network isolation from an environment variable. Image ID and checksum are recorded in the host-side release manifest. Do not install, download, or update dependencies at assessment time.
