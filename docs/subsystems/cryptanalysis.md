# Cryptanalysis capability plugins

English | [中文](cryptanalysis.zh.md)

The cryptanalysis subsystem ships the PQAgent assessment skills in Crypto Harness and exposes deployment-configured local commands as model tools without adding domain methods to the core harness. The default Web profile enables the bundled skill provider and leaves the command adapter disabled. A separate opt-in overlay configures the PQAgent doctor and PDF-reading commands for an image that provides the required tools.

## Table of Contents

- [Architecture](#architecture)
- [Skill discovery](#skill-discovery)
- [Local command tools](#local-command-tools)
- [Profile composition](#profile-composition)
- [Security and ownership](#security-and-ownership)
- [Known limitations](#known-limitations)
- [Further Exploration](#further-exploration)

-----

<a id="architecture"></a>
## Architecture

| Package | Responsibility |
|---|---|
| [`skill-cryptanalysis`](../../packages/cryptanalysis/skill-cryptanalysis/README.md) | Registers a bundled skill provider with `ctx.skills` and loads direct skill directories from packaged assets or a configured absolute root. |
| [`tool-cryptanalysis-local`](../../packages/cryptanalysis/tool-cryptanalysis-local/README.md) | Registers configured local commands with `ctx.tools`, maps declared scalar parameters to argv, and uses the shared approval, sandbox, and subprocess services. |
| [`bundle-cryptanalysis`](../../packages/cryptanalysis/bundle-cryptanalysis/README.md) | Inserts the active skill provider and disabled local-command adapter into a profile and ships the opt-in PQAgent overlay. |

The packages extend the shared [skill](skills.md), [tool](tools.md), [approval](approval.md), [sandbox](sandbox.md), and [subprocess](subprocess.md) subsystems. They add no separate Cryptanalysis service or event scope, so the owning subsystem page has no generated Cordis API.

-----

<a id="skill-discovery"></a>
## Skill discovery

Each direct child directory under the configured skill root is one skill and must contain `SKILL.md`. The directory name must match the frontmatter `name`; `description` is required, and invocation flags and metadata follow the shared skill contract. Relative resources in a loaded body resolve from that skill directory.

The packaged provider scans 12 skill directories covering 11 families: lattice, code-based, hash, HQC, isogeny, MPC-in-the-head, multivariate, post-quantum key exchange, symmetric, UOV, and crypto-paper formal verification. The legacy `attice-cryptography-security-skill` spelling is retained beside canonical `lattice-cryptography-security-skill`; their instructions match and only the frontmatter name differs. All 12 packaged entries are model- and user-invocable.

Omitting `assetRoot` selects the packaged assets. Setting it to an absolute directory such as `/opt/pqagent/skill-release/skills` replaces the provider's discovery root without changing the harness. Skill summaries enter the Session catalog; complete bodies and referenced resources load only through the shared `skill` tool.

-----

<a id="local-command-tools"></a>
## Local command tools

Each entry in `tools` declares a model-visible name, description, scalar parameters, executable, fixed arguments, working directory, timeout, termination grace, output limits, permission mode, and environment allowlist. The [configuration catalog](../config-catalog.md#deepseek-aidsh-tool-cryptanalysis-local) is authoritative for accepted fields and bounds.

The adapter validates every configuration entry and resolves each executable and working directory before registering any tool. An invocation validates the arguments, maps each declared value to separate argv elements without shell parsing, narrows the configured permission mode against the Session policy, requests one-shot approval when needed, and confines argv before starting a provider-managed process range. Completion, timeout, cancellation, and disposal wait for that range.

The opt-in `bundle-cryptanalysis/pqagent.patch.yml` overlay supplies two scalar-command entries. `pqagent_doctor` runs `pqagent doctor` with no model parameters, read-only permission, a 120,000 ms timeout, 1,000 ms termination grace, and 262,144 bytes per output stream. `pqagent_read_pdf` maps `pdf` and `output` as required positional arguments and `ocr`, `language`, and `maxPages` as optional `--ocr`, `--language`, and `--max-pages` options, with workspace-write permission, a 300,000 ms timeout, and 65,536 bytes per stream. Both use an existing working directory from `PQAGENT_WORKSPACE`, defaulting to `/workspace/results`, and an empty environment allowlist.

Each captured stream is bounded independently. A non-zero exit, signal, timeout, output overflow, invalid argument, unavailable sandbox, or process failure remains a distinct result. `CryptanalysisToolError` carries stable `CRYPTANALYSIS_*` codes for adapter failures; argument validation uses the shared `ToolArgsError`. Analysis programs invoked by the skills through Bash are not entries in this adapter and follow the shell tool's policy instead.

-----

<a id="profile-composition"></a>
## Profile composition

`bundle-cryptanalysis` inserts `skill-cryptanalysis` enabled and `tool-cryptanalysis-local` disabled through its declared `cordis.patch.yml`. No command is enabled without deployment-owned executable resolution, an existing working directory, limits, and permissions.

`pqagent.patch.yml` is exported and shipped but is not the bundle's declared patch, so it is never loaded automatically. A later `--patch` overlay targets the existing `tool-cryptanalysis-local` row, changes its disposition to enabled, and replaces its complete configuration. A separate later patch may set `skill-cryptanalysis.assetRoot` when the deployment wants the image's skill directory instead of packaged assets.

The [cryptanalysis integration guide](../user/guide/cryptanalysis.md) owns deployment examples, container requirements, enablement, disablement, and operational checks.

-----

<a id="security-and-ownership"></a>
## Security and ownership

The configured permission mode is the maximum file access for that command. A narrower Session requires approval before execution; a wider Session is narrowed to the configured mode. The model cannot widen the mode through tool arguments. Sandboxing constrains file effects and does not isolate network access or process visibility.

The PQAgent overlay requires an image that provides `pqagent` and `pqagent-read-pdf` on `PATH`, `/opt/pqagent/runtime`, `/opt/pqagent/source-manifest.json`, the analysis toolchain used by the selected skills, and Poppler plus Tesseract language data for PDF extraction. The reference image `pqagent-security:2026.10.20-web-r2` contains those components. The packaged Python helpers use `/opt/pqagent` by default and honor `PQAGENT_ROOT`; missing runtime files produce an actionable error or source-history fallback rather than an opaque traceback.

`envAllowlist` contains environment names, not values. The subprocess service first removes secret-shaped and harness variables; the adapter then copies only the named variables from the server environment. The PQAgent overlay deliberately allows no injected environment values. Credentials must come from server-side secret injection and must never enter configuration, prompts, tool arguments, stdout, or stderr.

The local adapter executes on the Harness Host, and the in-process crypto tenant policy does not isolate agent processes. All browser users share the Harness OS user, so agents and session shell tools can reach paths the OS user can read, including the shared credential file. Untrusted multi-user deployments require one Harness process and OS user per tenant or one container per tenant with separate writable volumes and credential stores. The [crypto tenant subsystem](crypto-tenant.md#known-limitations) owns the execution-isolation limits.

Model-visible tool definitions, calls, results, skill summaries, and loaded skill bodies remain reconstructable through the shared Session log.

-----

<a id="known-limitations"></a>
## Known limitations

- The package supplies skill content and adapter wiring, not the PQAgent binaries, analysis toolchain, or container image.
- The local adapter supports only scalar string, integer, number, and boolean parameters; arrays, files, JSON objects, stdin protocols, streaming progress, and remote execution require a dedicated adapter.
- Complex analysis programs invoked by skill instructions run through Bash and therefore do not receive per-command adapter configuration or approval prompts.
- Environment injection is not a secret-store integration.
- Local execution shares the Harness OS user across browser users; hard isolation requires separate processes, OS users, or containers.
- The reference image contains Node 22.22.2 while this repository requires `^24.22.3 || >=26.13.1`; containerizing this checkout requires a compatible Node runtime.

-----

<a id="further-exploration"></a>
## Further Exploration

- [Cryptanalysis package group](../../packages/cryptanalysis/README.md) — package contracts, bundled skills, and model effects.
- [Cryptanalysis integration guide](../user/guide/cryptanalysis.md) — container setup, overlay use, and deployment requirements.
- [Skill subsystem](skills.md) — catalog precedence, invocation policy, and loading semantics.
- [Crypto tenant subsystem](crypto-tenant.md) — shared-OS-user limits and deployment guidance.

## Dev Note

None.
