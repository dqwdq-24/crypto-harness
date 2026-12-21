---
name: lattice-cryptography-security-skill
description: Perform evidence-driven security assessment of lattice-based post-quantum cryptographic algorithms, with lattice signatures as the highest-priority use case. Use when reviewing a lattice scheme from specifications, papers, source code, parameter sets, or test vectors; decomposing LWE/RLWE/MLWE/SIS/MSIS/NTRU assumptions; testing key-forgery or equivalent-key/key-recovery paths; testing signature forgery; reproducing concrete classical/quantum security-strength estimates; auditing proof reductions and implementation security using tools prepared and verified before assessment; and generating bilingual Chinese/English reports in which every finding includes executable reproduction code, repeated stability validation, exact commands, and auditable evidence. Supports lattice KEM/PKE secondarily, but do not use it as a generic non-lattice PQC assessor.
author: Anxiao Song
affiliation: CityU of Macau; Xidian University
created: 2026-10-05
creation_date: 2026-10-05
---

# Attice Cryptography Security Skill

## Goal

Produce a **reproducible, attack-objective-driven security assessment of a lattice-based algorithm**. Treat supplied specifications and code as the primary source. Decompose the construction before running tools, prioritize key forgery, signature forgery, and concrete security strength, preserve evidence, and generate synchronized Chinese and English reports.

The final report is not allowed to contain a finding that cannot be reproduced and repeatedly validated. Every `DESIGN-*`, `PROOF-*`, and `CODE-*` finding must carry source-backed reproduction code, an exact command, a stability record, and auditable evidence.

## Runtime portability

Keep the assessment core product-neutral. `SKILL.md`, `scripts/`, `references/`, `assets/`, the manifest schema, and all reproduction bundles are the source of truth. Product-specific metadata must never contain unique cryptanalytic logic.

- `agents/openai.yaml` is OpenAI-facing UI metadata, not the assessment engine.
- Treat Codex and OpenCode as native Agent Skills hosts for this package. Both must load this same root `SKILL.md`; do not maintain forked copies of the cryptanalytic workflow.
- Treat DeepSeek as a model/provider compatibility target. Run this skill through a shell-capable host such as Codex or OpenCode configured to use DeepSeek. Direct API-only use without a file/shell harness is analysis-only and must remain `PENDING` for execution-backed claims.
- Use the product guides under `integrations/codex/`, `integrations/opencode/`, and `integrations/deepseek/` for host-specific setup.
- Use `scripts/install_product.py` only for project-local installation inside the active sandbox project. Use `scripts/check_product_compat.py` before distribution.
- Do not depend on proprietary model tool names for correctness. All mandatory validation must be expressible as local CLI commands and file artifacts.
- Treat the active project directory as the writable sandbox root. Keep Skill runtime code in the project-local Skill installation and generated assessment data under `<project>/.attice/cases/`. The separate preparation step installs managed dependencies under a shared `ATTICE_TOOL_ROOT`; assessment jobs only read and invoke them.
- Never default to user-home caches, user-local Skill directories, system-wide package installation, or vendor-specific temp locations. Explicit user-provided output paths may be honored only when the user intentionally overrides the project-local default.
- Resolve the project root at runtime from `--project-root`, then `ATTICE_PROJECT_ROOT`, then the current working directory/project-local Skill installation. Do not hard-code `/mnt/data`, workspace IDs, connector IDs, or other host-specific paths.
- If a host cannot execute local commands, it may perform source review and planning, but must not mark attacks, estimators, stability tests, or evidence checks as executed; final status remains `PENDING`.
- A product adapter may change invocation syntax or UI presentation only. It may not weaken reproduction, repeated-validation, cross-validation, evidence-integrity, bilingual-report, or severity requirements.

### Supported product adapters

- **Codex**: native `SKILL.md` use. Install only project-local under `<project>/.codex/skills/attice-cryptography-security-skill/`.
- **OpenCode**: native `SKILL.md` use. Install only project-local under `<project>/.opencode/skills/attice-cryptography-security-skill/`. Optional OpenCode agent/command wrappers are provided under `integrations/opencode/`.
- **DeepSeek**: use DeepSeek as the provider/model behind either Codex or OpenCode, then load the exact same skill from the corresponding host skill directory. Never place API keys in the skill package or evidence manifest.


## Non-negotiable rules

1. Focus on lattice cryptography. Identify the exact LWE/RLWE/MLWE/SIS/MSIS/NTRU or related lattice problem before assigning attacks or bit-security claims.
2. For a **signature algorithm**, always evaluate these three priority tracks before broader checks:
   - `KEY_FORGERY`: forge, recover, derive, or substitute a signing key/equivalent key accepted for the target public key or identity model.
   - `SIGNATURE_FORGERY`: create a fresh valid signature under the target public key under the claimed EUF-CMA/SUF-CMA or other security notion.
   - `SECURITY_STRENGTH`: reproduce concrete classical and quantum security estimates for every claimed parameter set and relevant attack family.
3. Decompose first, attack second. Do not run generic tools and infer security before mapping key generation, signing/verification, distributions, norm bounds, rejection/abort logic, encodings, randomness, and assumptions.
4. Separate **algorithm design**, **formal proof**, and **implementation code**. Evidence from one dimension never substitutes for another.
5. Never claim a tool result unless it actually ran. Required tools must be prepared and verified **before** an assessment starts. During an assessment, run `scripts/ensure_security_tools.py --no-install` to record availability; never install or update tools in the assessment session. If a required capability is missing, mark it `BLOCKED`, keep affected coverage `PARTIAL` and rating `PENDING`, and request a separate preparation run before retrying.
6. Never equate a proof gap with a practical break. Record the exact proposition, dependent claims, reachability, and exploitability.
7. Never equate an estimator output with a proof. Record estimator version/commit, attack model, parameters, cost metric, and interpretation.
8. Never silently repair the scheme. Record original behavior first; place proposed changes only under remediation.
9. Use exactly four risk levels: `Severe`, `High`, `Medium`, `Low`, rendered in Chinese as `严重`, `高`, `中`, `低`. Use `PENDING` while required coverage is incomplete.
10. Maintain one `assessment_manifest.json`; generate both Chinese and English reports from it. User-facing prose must be bilingual objects `{ "zh": "...", "en": "..." }`.
11. **Every finding requires reproduction code.** Final validation must fail unless a finding contains at least one reproduction source file, an entry command, expected result, actual result, and evidence path(s).
12. Reproduction scope must be honest:
    - If a full-parameter break is demonstrated, state it explicitly.
    - If only a reduced/toy instance is feasible, label it as a structural demonstration, not a real break.
    - If the issue is a security-strength concern, the reproduction may be a pinned estimator script.
    - If the issue is a proof gap, the reproduction may be a formal-verifier file, exact counterexample program, or deterministic check of the failed premise.
    - If the issue is implementation-specific, the reproduction must exercise the affected real code path when practical.
13. Do not use attack code on unrelated third-party systems. Reproduction is scoped to the supplied algorithm/package and local test instances.
14. **A one-off success is not a confirmed finding.** Every final finding must pass the repetition policy in `references/stability-validation.md` and reach `stability.status=CONFIRMED`.
15. Require independent cross-validation for every `Severe` or `High` finding. A second method, checker, implementation, or independent verification path must confirm the primary observation before final publication.
16. Preserve per-run evidence: seed, command, exit code, runtime, output hashes, environment fingerprint, and evidence paths. Do not overwrite failed or contradictory runs.
17. Treat manual analysis, source review, and self-written Python estimators as **supporting/cross-check evidence only**. They cannot by themselves satisfy a required tool capability or justify `COMPLETE`.
18. For `SECURITY_STRENGTH`, execute a recognized external lattice estimator on source-derived parameters. The default required tool is `malb/lattice-estimator`; `fpylll`/`fplll` must also be used for reduced-instance or lattice-reduction validation where applicable.
19. If the supplied paper/specification claims a formal security theorem or game-based proof, execute at least one **scheme-specific, source-derived** computational proof obligation using EasyCrypt or CryptoVerif. A generic smoke test, tool startup, manually written proof summary, or paper reading does not count as proof validation.
20. If source code is supplied, implementation coverage requires actual execution of static analysis, sanitizer instrumentation, a dynamic-analysis tool, and fuzzing against the supplied code. Tool availability alone does not count. Record each completed capability with `scripts/record_tool_run.py`.

## Required workflow

### 0. Create the assessment case

Run all commands from the project directory. Set `SKILL_ROOT` to the project-local installed Skill directory. If `CASE_DIR` is omitted, `init_assessment.py` creates the case under `<project>/.attice/cases/<source-name>/` and prints the resolved path.

```bash
export ATTICE_PROJECT_ROOT="$(pwd)"
CASE_DIR="$(python "$SKILL_ROOT/scripts/init_assessment.py" --source ALGORITHM_PATH)"
python "$SKILL_ROOT/scripts/inventory_source.py" ALGORITHM_PATH --output "$CASE_DIR/source_inventory.json"
```

Before starting any assessment, the operator runs the separate tool-preparation step and verifies its shared tool inventory. The assessment only checks that inventory. `ATTICE_TOOL_ROOT` points to the prepared root; for an orchestrated queue it is shared across jobs. For a lattice signature with both code and a claimed proof, run:

```bash
python "$SKILL_ROOT/scripts/ensure_security_tools.py" \
  --project-root "$ATTICE_PROJECT_ROOT" \
  --case-dir "$CASE_DIR" \
  --profile lattice-signature \
  --proof-claimed \
  --code \
  --tool-root "$ATTICE_TOOL_ROOT" \
  --no-install \
  --manifest "$CASE_DIR/assessment_manifest.json"
. "$CASE_DIR/evidence/tooling/tool_env.sh"
python "$SKILL_ROOT/scripts/check_security_tools.py" --project-root "$ATTICE_PROJECT_ROOT" --root "$ATTICE_TOOL_ROOT" --output "$CASE_DIR/tool_inventory.json"
python "$SKILL_ROOT/scripts/check_formal_tools.py" --project-root "$ATTICE_PROJECT_ROOT" --root "$ATTICE_TOOL_ROOT" --smoke > "$CASE_DIR/formal_tool_inventory.json"
```

Omit `--proof-claimed` only when the supplied material truly contains no formal security theorem/reduction claim. Omit `--code` only when no implementation is in scope. If a prepared tool is unavailable, preserve `evidence/tooling/tool_installation.json`, set the capability `BLOCKED`, and keep the affected dimension `PARTIAL/PENDING`; do not install inside this assessment.

Read these references before issuing findings:

- `references/assessment-scope.md`
- `references/lattice-signature-checklist.md`
- `references/evidence-rules.md`
- `references/tool-selection.md`
- `references/tool-installation.md`
- `references/report-mapping.md`
- `references/reproduction-patterns.md`
- `references/stability-validation.md`
- `integrations/README.md` and the relevant product guide when running on Codex, OpenCode, or DeepSeek-backed hosts

### 1. Intake and source map

Inspect the whole package and create `source_map.md`. Identify:

- specification/paper/appendices and claimed security notion;
- reference and optimized implementations;
- all parameter sets and parameter definitions;
- KAT/test vectors and build systems;
- key generation, sign, verify, packing/parsing, sampling, hashing/XOF, rejection/abort logic;
- formal proof, reduction, assumptions and claimed concrete security;
- any external parameter-generation or security-estimation script.

Do not fill gaps from general knowledge without labeling them as external analysis.

### 2. Lattice decomposition before testing

Create `lattice_decomposition.md` and `attack_surface.md` before any final attack conclusion.

For each parameter set, record at least:

1. construction family: LWE/RLWE/MLWE/SIS/MSIS/NTRU/other;
2. ring/module definition and dimensions (`n`, `k`, `l`, rank/module dimensions as applicable);
3. modulus `q` and coefficient representation;
4. secret, error, mask and ephemeral distributions;
5. public-key relation and secret-key relation;
6. signature equation and verifier acceptance equation;
7. challenge derivation and challenge entropy;
8. norm bounds, rejection bounds, hint/decomposition bounds, rounding/compression if present;
9. hash/XOF domain separation and transcript inputs;
10. randomness/nonce/seed dependencies;
11. claimed assumptions and exact theorem/security target;
12. mapping from each secret quantity to code variables and source locations.

Then create a dependency graph:

`input -> sampled secrets/randomness -> algebraic relations -> signature/public transcript -> verification constraints -> security assumption`

Every subsequent attack hypothesis must point to one or more nodes/edges in this graph.

### 3. Priority track A: key forgery / equivalent signing key / key recovery

For lattice signatures, explicitly test whether an adversary can produce a signing capability corresponding to the target verification key without the legitimate secret.

Check, where applicable:

- direct secret/equivalent-secret recovery as an LWE/MLWE/NTRU decoding or short-vector problem;
- public-key relation degeneracy, rank loss, weak keys, malformed-key acceptance, non-canonical key encodings;
- equivalent private keys or trapdoor ambiguity that preserve verification behavior;
- public-key substitution/registration ambiguity when the security model permits attacker-chosen keys;
- nonce/seed/state reuse that turns signatures into linear relations on secret coefficients;
- rejection/abort or side-channel observations that leak enough information to reconstruct an equivalent signer;
- algebraic elimination or linearization exposed by parameter/implementation mistakes.

For every candidate path:

1. state attacker inputs and observations;
2. derive the equations available to the attacker;
3. state the lattice problem or implementation weakness that remains;
4. build the smallest faithful reproduction harness;
5. run it on the real parameter set when computationally feasible;
6. otherwise run a reduced structural test and separately reproduce the full-parameter cost estimate;
7. record whether the result is `DEMONSTRATED`, `PLAUSIBLE`, or `NOT_ESTABLISHED`.

### 4. Priority track B: signature forgery

Treat the claimed forgery notion as the target, not merely verifier acceptance on known messages.

Check, where applicable:

- direct short-vector/SIS/MSIS forgery satisfying the verifier equation;
- challenge-space weakness, insufficient entropy, challenge collisions or grinding;
- Fiat-Shamir transcript omission, domain-separation failure, replay/context ambiguity;
- malleability/non-canonical encoding leading to a second signature for SUF-CMA claims;
- norm-bound bypass, integer/representation mismatch, overflow, missing range checks;
- hint/decomposition/rounding inconsistencies;
- rejection-sampling bias or nonce/mask reuse enabling secret recovery followed by forgery;
- verifier/parser differentials between reference and optimized implementations;
- fault or malformed-input paths that cause unintended acceptance.

A claimed signature-forgery finding is `DEMONSTRATED` only when the reproduction produces a verifier-accepted fresh forgery under the stated threat model. Otherwise describe exactly what prerequisite remains.

### 5. Priority track C: concrete security strength

For every parameter set, reproduce the relevant cost estimates rather than copying claimed bit levels.

At minimum consider:

- primal lattice attacks;
- dual lattice attacks;
- hybrid/guessing variants when the secret/error distribution makes them relevant;
- BKW/decoding-style attacks when applicable;
- SIS/MSIS short-vector attacks for forgery targets;
- NTRU-specific primal/dual/subfield or related attacks when applicable;
- exhaustive/challenge/hash attacks, including quantum square-root effects where the security claim depends on them;
- multi-target effects and query bounds when claimed security levels depend on them.

Use pinned versions/commits of estimators. The primary result must come from an executed external estimator such as `malb/lattice-estimator`; a locally authored estimator may only cross-check formulas/results and must be labeled as such. If the prepared estimator is missing, mark the capability `BLOCKED` and request a separate preparation run. Record:

- exact estimator/tool and commit/version;
- all parameter inputs and distribution conventions;
- attack variant;
- classical cost, quantum cost, memory and success probability when available;
- cost unit (bit operations, gates, cycles, lattice-reduction model, etc.);
- the minimum reproduced security level across applicable attacks;
- difference from the algorithm's claimed level.

Never merge incomparable cost metrics into one number without explaining the conversion.

### 6. Broader lattice design checks

After the three priority tracks, apply `references/lattice-signature-checklist.md`, including:

- correctness and failure/abort behavior;
- rejection sampling and distributional leakage;
- norm and canonicality checks;
- challenge generation and transcript binding;
- randomness, seed, nonce and domain separation;
- encoding/packing canonicality;
- malformed-input behavior;
- weak-key subsets and parameter degeneracy;
- ROM/QROM assumptions and transform preconditions.

For KEM/PKE, use the relevant lattice items in `references/family-checklists.md` but keep signature-specific tests disabled when not applicable.

### 7. Formal-proof assessment

Create `reduction_graph.md` and `formalization_plan.md`.

Audit target theorem -> games/hybrids -> reductions -> assumptions/lemmas, including distributions, oracle simulation/programming, abort events, advantage loss, runtime/query loss, theorem preconditions, and parameter constraints.

Use the smallest suitable formal tool. If the security proof is computational/game-based, prefer EasyCrypt or CryptoVerif and formally encode at least one source-derived critical game hop, reduction premise, probability bound, oracle-programming obligation, or theorem precondition. The formal file must name the exact source theorem/lemma/game it represents. Generic smoke examples under `examples/smoke/` only verify installation and **never** satisfy proof coverage.

If EasyCrypt/CryptoVerif is absent from the prepared tool root, mark it `BLOCKED` and request a separate preparation run. For every proof finding, create a reproducible verifier/counterexample artifact and record the executed tool with `scripts/record_tool_run.py --capability formal_computational ... --scheme-specific --source-derived`. A failed formal obligation only invalidates the modeled step and dependent claims, not automatically the construction. Proof coverage remains `PARTIAL` until the required formal capability is `CONFIRMED`.

### 8. Implementation assessment

Start with the reference implementation and then compare optimized variants. Before testing, check the prepared tool inventory with `--code --no-install`; record missing analyzers as `BLOCKED`. Then:

1. build and reproduce KAT/unit tests;
2. execute at least one external static analyzer (`scan-build`, `cppcheck`, or `semgrep`) on the supplied code;
3. compile and execute the target paths with ASan/UBSan or equivalent, then run a dynamic analyzer such as Valgrind where supported;
4. run at least three fuzzing campaigns with AFL++ or libFuzzer against key parsing, signature parsing, verification and malformed inputs;
5. inspect and measure secret-dependent branches/memory access where practical;
6. audit RNG/seed/nonce handling and zeroization;
7. compare verifier behavior across implementations;
8. trace any implementation finding back to the lattice equation or security property it can affect.

Implementation findings also require a local reproduction harness. Record the static-analysis, sanitizer, dynamic-analysis, and fuzzing executions as separate capability runs in `tool_execution`. If a required tool cannot be installed after all fallbacks, code coverage must remain `PARTIAL` and code rating `PENDING`.

### 9. Finding record and mandatory reproduction bundle

For every finding, populate:

- `id`, `name`, `problem_type`, `attack_objective`;
- `description`, `detection_result`, `security_impact`, `fix_recommendation` when applicable;
- affected source locations and lattice relation/assumption;
- `evidence_type`, exploitability, severity, confidence and limitations;
- exact tool/version/command/logs;
- attack complexity when applicable;
- `reproduction` object containing:
  - `scope`: `FULL_PARAMETERS`, `REDUCED_INSTANCE`, `ESTIMATOR_REPRODUCTION`, `FORMAL_COUNTEREXAMPLE`, or `IMPLEMENTATION_HARNESS`;
  - `files[]`: path, language, and complete source content;
  - `entry_file`;
  - `command`;
  - `working_directory`;
  - `prerequisites`;
  - bilingual `expected_result`;
  - bilingual `actual_result`;
  - `evidence_files`.

Do not write only pseudocode in `reproduction.files[].content`. The content must be executable or verifier-consumable in the declared environment.

After updating the manifest, materialize the exact report code to disk:

```bash
python scripts/materialize_reproductions.py CASE_DIR/assessment_manifest.json --case-dir CASE_DIR
```

This creates `CASE_DIR/repro/<FINDING-ID>/...`. Do not manually edit the materialized copy; update the manifest and regenerate it so the report and reproduction files stay byte-consistent.

### 10. Repeated stability validation and independent confirmation

Read `references/stability-validation.md`. Do not promote a finding to final status after a single successful run.

For deterministic reproduction, run at least 3 clean repetitions. For stochastic key-recovery, key-forgery, signature-forgery, or lattice-reduction experiments, use at least 30 independent seeds/keys/messages unless the experiment is explicitly deterministic. For side-channel work, use at least 5 independent measurement batches; for fuzzing, at least 3 independent campaigns; for pinned estimators and formal checkers, at least 2 clean deterministic repetitions.

Use the bundled runner when applicable:

```bash
python scripts/run_stability_suite.py \
  --command "REPRO_COMMAND" \
  --workdir CASE_DIR/repro/FINDING-ID \
  --runs 30 \
  --mode STOCHASTIC \
  --seed-base 1000 \
  --output-dir CASE_DIR/evidence/stability/FINDING-ID \
  --case-dir CASE_DIR
```

Harnesses that use randomness should consume the `ATTICE_SEED` environment variable. Record the resulting statistics and every run record in `finding.stability`. Final validation requires `stability.status=CONFIRMED`.

The three priority tracks also require `campaigns[]` even when no vulnerability is found. For every in-scope parameter set, record at least one confirmed campaign for `KEY_FORGERY`, `SIGNATURE_FORGERY`, and `SECURITY_STRENGTH` as applicable. A negative conclusion such as "attack not established" is not publishable without repeated campaign evidence.

For `Severe` and `High` findings, populate `finding.cross_validation` and independently confirm the result. Examples: verify a forged signature with the untouched reference verifier; independently parse and compare estimator parameters; reproduce the same verifier differential in a second implementation. The confirmation must be independent from the primary attack harness and must preserve evidence.

If repetitions disagree, set `UNSTABLE`, investigate the cause, and do not publish the finding as confirmed. Stable reduced-instance attacks remain reduced-instance evidence and do not become full-parameter breaks.

### 11. Coverage and risk rating

Use `references/assessment-scope.md`. For a lattice signature, design coverage cannot be `COMPLETE` until all three priority tracks (`KEY_FORGERY`, `SIGNATURE_FORGERY`, `SECURITY_STRENGTH`) are explicitly assessed for every in-scope parameter set.

Risk levels:

- `Severe` / `严重`: demonstrated or strongly evidenced failure of a core security goal, such as practical full-parameter key/signature forgery or security far below the claimed target.
- `High` / `高`: concrete issue materially reduces security or plausibly enables a core break under relevant conditions.
- `Medium` / `中`: substantive weakness or proof/parameter concern requiring remediation or further verification, without evidence of a full core break.
- `Low` / `低`: limited-impact issue, hardening/assurance gap, or no confirmed security-impacting issue after complete coverage.

Use `PENDING` until coverage is complete. Never derive severity solely from a scanner label or a toy-instance success.

### 12. Validate, materialize, and render bilingual reports

Run:

```bash
python scripts/validate_manifest.py CASE_DIR/assessment_manifest.json
python scripts/materialize_reproductions.py CASE_DIR/assessment_manifest.json --case-dir CASE_DIR
python scripts/render_report.py CASE_DIR/assessment_manifest.json --lang both --output-dir CASE_DIR
```

Before final publication, hash all logs/evidence/formal artifacts and then validate:

```bash
python scripts/hash_evidence.py CASE_DIR
python scripts/validate_manifest.py CASE_DIR/assessment_manifest.json --final
```

Final validation must reject:

- `schema_version` older than the current tool-execution schema;
- missing `PREPARED_TOOLS_REQUIRED` inventory evidence;
- any required tool capability that is `BLOCKED`, merely `AVAILABLE`, or lacks a scheme-specific source-derived execution record;
- security-strength findings supported only by a custom/manual estimator instead of an executed external `lattice-estimator`;
- claimed formal proofs without a scheme-specific EasyCrypt/CryptoVerif execution;
- source-code assessments without confirmed static-analysis, sanitizer, dynamic-analysis, and fuzzing executions;
- incomplete lattice-signature priority tracks;
- findings without bilingual conclusions;
- findings without executable reproduction source;
- reproduction bundles without commands/expected/actual results/evidence;
- findings without confirmed repeated stability validation;
- Severe/High findings without independent cross-validation;
- `PENDING` final ratings;
- tool claims without executed evidence;
- missing evidence files, missing SHA-256 entries, or evidence hash mismatches.

## Required outputs

A complete case should contain at least:

- `source_map.md`
- `lattice_decomposition.md`
- `attack_surface.md`
- `algorithm_spec.md`
- `security_model.md`
- `reduction_graph.md`
- `formalization_plan.md`
- `assessment_manifest.json`
- `evidence/tooling/tool_installation.json` and `evidence/tooling/tool_env.sh`
- scheme-specific formal verifier inputs/logs under `formal/` and `evidence/proof/` when a proof is claimed
- external lattice-estimator and lattice-reduction logs under `evidence/design/`
- static-analysis, sanitizer, dynamic-analysis, and fuzzing logs under `evidence/code/` when code is supplied
- `repro/<FINDING-ID>/...` for every finding
- `evidence/stability/<FINDING-ID>/...` with every repeated run
- `logs/` and `evidence/`
- `security_assessment_report_zh.md`
- `security_assessment_report_en.md`

The reports must contain the reproduction code, command, expected result, actual result, scope/limitations, stability summary, repeated-run statistics, independent cross-validation status when required, and evidence files **inside each finding's detailed record**, not only as external attachments.
