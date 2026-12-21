# Cryptanalysis plugins

English | [中文](cryptanalysis.zh.md)

## Summary

Crypto Harness loads cryptanalysis capabilities as Cordis packages instead of hard-coding team methods into the core. The default Web profile attaches 12 bundled PQAgent skill directories covering 11 families and inserts the local command adapter in disabled state. The opt-in `pqagent.patch.yml` overlay enables `pqagent_doctor` and `pqagent_read_pdf` when the deployment provides the PQAgent container tools and an existing writable workspace. The tools run on the Host running Crypto Harness; network isolation, container contents, and per-user separation remain deployment responsibilities.

## Table of Contents

- [Package layout](#package-layout)
- [Packaged skills](#packaged-skills)
- [Use the PQAgent container](#use-the-pqagent-container)
- [Configure local tools](#configure-local-tools)
- [Permissions, isolation, and cloud security](#permissions-isolation-and-cloud-security)
- [Enable or disable the bundle](#enable-or-disable-the-bundle)
- [Integration checklist](#integration-checklist)
- [Further Exploration](#further-exploration)

<a id="package-layout"></a>
## Package layout

The capability lives under `packages/cryptanalysis/`. `skill-cryptanalysis` ships and discovers the bundled skills, `tool-cryptanalysis-local` maps configured local commands to model tools, and `bundle-cryptanalysis` inserts both rows into a profile. The [package group](../../../packages/cryptanalysis/README.md) links each package contract and the generated configuration catalog.

New `web` profiles load `@deepseek-ai/dsh-bundle-cryptanalysis` after `@deepseek-ai/dsh-web-app`. Existing profiles created before the bundle entered the Web template keep their saved bundle list; add the bundle to that profile or copy the two rows from its `cordis.patch.yml` into a later overlay.

<a id="packaged-skills"></a>
## Packaged skills

Each skill is one direct child directory containing `SKILL.md`. The directory name and YAML frontmatter `name` must match; `description` is required. Optional `whenToUse`, `metadata`, `disable-model-invocation`, and `user-invocable` fields follow the shared skill contract. Loaded bodies may refer to sibling scripts or references through relative paths, which resolve from that skill directory.

The package contains 12 skill directories from the PQAgent Skills 2026.10.20 release: `attice-cryptography-security-skill`, `code-based-cryptography-security-skill`, `crypto-paper-formal-verifier`, `hash-cryptography-security-skill`, `hqc-security-assessment-skill`, `isogeny-cryptography-security-skill`, `lattice-cryptography-security-skill`, `mpc-in-the-head-security-skill`, `multivariate-cryptography-security-skill`, `post-quantum-key-exchange-security-skill`, `symmetric-cryptography-security-skill`, and `uov-security-assessment-skill`. They cover 11 families because `attice-cryptography-security-skill` is the legacy-spelling compatibility alias for canonical `lattice-cryptography-security-skill`; the alias has the same instructions and only its frontmatter name differs, so loading both is redundant.

All 12 skills have non-empty descriptions and are available to model and user invocation. Their methodology, report contracts, fixtures, references, scripts, examples, tests, integrations, and agent metadata are preserved from the release, except for the three helper path adaptations described under [Use the PQAgent container](#use-the-pqagent-container).

Omit `assetRoot` to use the 12 packaged directories. Set `assetRoot` to an absolute external directory, such as the PQAgent image's `/opt/pqagent/skill-release/skills`, to replace that provider's list with deployment-owned skill directories:

```yaml
- id: skill-cryptanalysis
  config:
    assetRoot: /opt/pqagent/skill-release/skills
```

The replacement directory must contain only direct skill folders; do not place reference or asset directories directly under `assetRoot`.

<a id="use-the-pqagent-container"></a>
## Use the PQAgent container

The `pqagent-security:2026.10.20-web-r2` image supplies `/opt/pqagent/runtime`, `/opt/pqagent/bin/pqagent`, `/opt/pqagent/venv`, `/opt/pqagent/source-manifest.json`, and `/opt/pqagent/skill-release/skills`. It also provides `pqagent-read-pdf` on `PATH`, Poppler (`pdfinfo`, `pdftotext`, `pdftoppm`), Tesseract with `eng` and `chi_sim` language data, and analysis executables including Python 3.12, GCC, G++, Clang, Cppcheck, Valgrind, AFL++, CMake, Ninja, OpenSSL, Z3, fplll, EasyCrypt, Why3, Alt-Ergo, CryptoVerif, ProVerif, Rocq, Isabelle, Tamarin, and Maude. `pqagent doctor` checks availability; a successful availability check does not prove a submitted algorithm.

The opt-in overlay targets the disabled `tool-cryptanalysis-local` row without changing `cordis.patch.yml`, so the default Web composition gains no tools from it. From a source checkout, apply it after the default Web layer:

```sh
crypto-harness --profile web \
  --patch packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
```

The installed package exports and ships the same file as `@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml`. Resolve that export from a project or profile that can see the installed package:

```sh
crypto-harness --profile web \
  --patch "$(node -p "require.resolve('@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml')")"
```

The overlay sets each tool's `workingDirectory` from `PQAGENT_WORKSPACE`, with `/workspace/results` as the default. Set the variable to an existing absolute directory when launching the profile:

```sh
PQAGENT_WORKSPACE=/srv/pqagent/results \
  crypto-harness --profile web --patch packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
```

The adapter resolves `pqagent` and `pqagent-read-pdf` on `PATH` and checks the working directory before registering any tool. A missing executable or directory leaves the adapter row failed and exposes no PQAgent tool; correct `PATH` or `PQAGENT_WORKSPACE` before startup.

The adapted Python helpers default to `/opt/pqagent` and honor `PQAGENT_ROOT` when a deployment places the toolchain elsewhere. The symmetric skill's `check_docker.py` and `check_toolchain.py` require `<root>/runtime/container_inventory.py` and exit with an actionable message when it is absent. The formal verifier's `check_formal_tools.py` reads `<root>/source-manifest.json` and falls back to installed source history with a clear message when the optional manifest is absent. `PQAGENT_ROOT` does not rewrite paths hardcoded inside image-provided wrappers; an alternate root must also provide the required commands on `PATH`.

Use `pqagent_doctor` when the container image, `PATH`, or installed toolchain may be incomplete and you need a readiness report before analysis. It is registered with read-only permission and a 262,144-byte limit on each output stream.

Use `pqagent_read_pdf` before inspecting a PDF specification, paper, or parameter document. Supply the PDF and a new output directory that does not already exist; the command writes `text.txt`, per-page text, and `extraction.json` with the source hash, page count, and extraction method for each page. `ocr` accepts `auto`, `always`, or `never`; `language` defaults to `eng+chi_sim`; and `maxPages` defaults to 500. Auto mode uses OCR only on pages with fewer than 20 alphanumeric characters, so retry with a fresh output directory and `ocr: always` for a corrupt text layer or a mixed document with missed images. Verify formulas, subscripts, matrices, parameters, and tables against the original page; OCR is approximate.

`tool-cryptanalysis-local` accepts only scalar string, integer, number, and boolean parameters mapped to separate argv elements. The two PQAgent commands fit that model. The many analysis programs invoked by the skills remain Bash-invoked tools whose arguments follow the shell tool's session policy, not configured entries in this adapter; use a dedicated adapter when an operation needs arrays, files, JSON objects, stdin protocols, streaming progress, or a remote execution host.

<a id="configure-local-tools"></a>
## Configure local tools

Enable `tool-cryptanalysis-local` with one `tools` entry per command. The [adapter contract](../../../packages/cryptanalysis/tool-cryptanalysis-local/README.md) defines every field, argument-binding rule, failure code, and limit, and the generated [configuration catalog](../../config-catalog.md#deepseek-aidsh-tool-cryptanalysis-local) owns accepted values and bounds.

`baseArgs` precede model-bound arguments. Each model value becomes a separate argv element, never shell syntax. The adapter rejects unknown, missing, or wrong-type arguments, bounds each captured stream independently, and returns `{ exitCode, stdout, stderr }` as JSON. Calls and results flow through normal tool registration, so model-visible inputs and outputs remain reconstructable from Session history. `envAllowlist` names server environment variables copied after the subprocess service's normal scrub; values are read at invocation time and never appear in configuration, tool arguments, or diagnostics.

<a id="permissions-isolation-and-cloud-security"></a>
## Permissions, isolation, and cloud security

`permissionMode` is the maximum file access assigned to that configured command. A narrower standing Session policy requires one-shot approval from the shared approval service before the process starts; a wider Session policy is narrowed to the configured mode. The model cannot escalate through tool arguments, and unavailable or rejected approval prevents execution. The overlay gives `pqagent_doctor` read-only permission and `pqagent_read_pdf` workspace-write permission, with an empty environment allowlist.

The adapter confines exact argv through the configured sandbox provider for `read-only` and `workspace-write`, then starts the provider-managed process range through `ctx.subprocess`. It waits for the range to terminate on completion, timeout, cancellation, or service disposal. Sandboxing governs file effects, not network access or process visibility, so deployment operators must still isolate networks and host resources. Run tools as an unprivileged account, keep binaries and scripts outside writable model workspaces, mount inputs read-only, and give each task a separate result directory inside the writable workspace.

The in-process crypto tenant policy is not an operating-system isolation boundary for agent tools. Authenticated users share the Harness OS user, and agents, Bash, and configured tools can read paths outside their tenant workspace or the shared credential file if the operating system permits it. For untrusted users, deploy one Harness process and OS user per tenant, or one container per tenant with separate writable volumes and credential stores, and route each authenticated user to the correct instance. The [crypto tenant subsystem](../../subsystems/crypto-tenant.md#known-limitations) owns the full isolation limits.

The reference image currently contains Node 22.22.2 and Harness runtime 0.1.7-rc.2. That Node version does not meet this checkout's `^24.22.3 || >=26.13.1` engine range, so packaging this repository's Harness inside a container requires a compatible Node runtime even though the image can run its bundled reference runtime.

<a id="enable-or-disable-the-bundle"></a>
## Enable or disable the bundle

The default Web layer enables `skill-cryptanalysis` and inserts `tool-cryptanalysis-local` as disabled. `pqagent.patch.yml` is a later row-level overlay; it is not the bundle's declared `cordis.patch.yml` and is never loaded implicitly. Apply it only in deployments prepared with the PQAgent executables and workspace.

To turn off the included capability, or to disable the adapter after applying the PQAgent overlay, apply a later patch that disables the desired rows:

```yaml
- id: skill-cryptanalysis
  disabled: true
- id: tool-cryptanalysis-local
  disabled: true
```

Removing the bundle from the profile's ordered bundle list avoids loading either row. Later patches win in profile order, so a disable overlay placed after `pqagent.patch.yml` removes its tools without editing the installed bundle.

<a id="integration-checklist"></a>
## Integration checklist

Before production use, the deployment owner must:

- Provide an image with the required executables and toolchain, including a compatible Node runtime when this checkout runs inside the container.
- Decide whether to use the packaged 12 skills or an approved `assetRoot`, then verify the selected collection with `pqagent_doctor`.
- Create the configured `PQAGENT_WORKSPACE` directory, mount inputs read-only, and give each task a new output directory under the writable result volume.
- Apply `pqagent.patch.yml` only after the base rows exist, and keep the default composition free of PQAgent tools until those prerequisites are met.
- Use an unprivileged OS account, explicit network policy, and per-user containers or processes for untrusted multi-user deployments.
- Provide credentials through server-side secret injection and allow only required variable names in `envAllowlist`; never place values in configuration, prompts, tool arguments, or output.

<a id="further-exploration"></a>
## Further Exploration

- [Cryptanalysis package group](../../../packages/cryptanalysis/README.md) — package contracts, bundled skills, and model effects.
- [Tool adapter contract](../../../packages/cryptanalysis/tool-cryptanalysis-local/README.md) — scalar parameter binding, sandbox behavior, and process limits.
- [Skill subsystem](../../subsystems/skills.md) — catalog, invocation policy, and resource loading.
- [Crypto tenant subsystem](../../subsystems/crypto-tenant.md) — shared-OS-user limits and deployment guidance.
- [Subprocess subsystem](../../subsystems/subprocess.md) — process ranges, output capture, and environment scrubbing.

## Dev Note

None.
