---
description: "Expose configured local cryptanalysis commands as model tools with validated argv, sandbox policy, approval, and bounded process lifecycle."
kind: "package-reference"
---

# @deepseek-ai/dsh-tool-cryptanalysis-local

English | [中文](README.zh.md)

## Summary

Expose a team’s local command-line tools to the model without adding tool-specific code to Crypto Harness. Each configured entry maps a declared scalar parameter schema to separate argv elements, applies the configured sandbox mode through the shared sandbox and approval model, and runs through the managed subprocess service with a deadline, output caps, and process-range cleanup. Supplying real commands, safe limits, descriptions, and credentials remains the deployment owner’s responsibility.

## Table of Contents

- [Use this package](#use-this-package)
- [Understand the implementation](#understand-the-implementation)
- [Further Exploration](#further-exploration)
- [Model Experience](#model-experience)
- [Known Limitations and Deferred Work](#known-limitations-and-deferred-work)
- [Dev Note](#dev-note)

-----

<a id="use-this-package"></a>
## Use this package

Add one `tools` entry for each command the team supplies. The generated [configuration catalog](../../../docs/config-catalog.md#deepseek-aidsh-tool-cryptanalysis-local) is authoritative for accepted fields and bounds. The following example uses the packaged deterministic helper only to show the complete wiring; replace its name, description, paths, arguments, limits, permissions, and allowlist with team-owned values.

```yaml
- name: '@deepseek-ai/dsh-tool-cryptanalysis-local'
  config:
    tools:
      - name: cryptanalysis_helper
        description: Run the configured local helper and return its stdout, stderr, and exit code.
        executable: /usr/bin/node
        baseArgs:
          - /opt/crypto-harness/examples/deterministic-helper.mjs
          - echo
        timeoutMs: 30000
        terminationGraceMs: 1000
        maxOutputBytes: 65536
        workingDirectory: /opt/crypto-harness/work
        permissionMode: workspace-write
        envAllowlist: []
        parameters:
          - name: label
            description: Text value passed to the helper.
            type: string
            required: true
            binding:
              kind: positional
          - name: verbose
            description: Include verbose diagnostics.
            type: boolean
            binding:
              kind: option
              flag: --verbose
```

`executable` must be an absolute path or a bare executable name; the plugin resolves it at load. `workingDirectory` must already be an absolute directory. `baseArgs` precede model-bound arguments, and parameters are bound in declaration order. A string, integer, number, or positional boolean contributes one value element; an option contributes its flag followed by the value; a boolean option contributes only its flag when true. Values are never concatenated into a shell command.

`permissionMode` is the maximum access the configured command receives. A wider standing Session policy is narrowed to this mode, while a narrower Session needs a one-shot approval through the shared approval service before any process starts. The model cannot request a wider mode through this adapter. `danger-full-access` is an explicit deployment choice that skips file confinement for that command.

`envAllowlist` names variables copied deliberately from the server process after the subprocess service performs its normal secret-shaped and harness-variable scrub. Only names are configuration; values are read at invocation time and never placed in tool arguments, descriptions, or diagnostics. List only variables the command actually needs.

The [cryptanalysis bundle](../bundle-cryptanalysis/README.md) ships `pqagent.patch.yml` as a deployment example that configures `pqagent_doctor` and `pqagent_read_pdf` for a prepared container. The overlay remains opt-in, and this adapter package supplies neither executable. Complex analysis programs invoked by skills through Bash do not become entries in this scalar adapter.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

Registration validates every field, resolves every executable, and checks every working directory before registering any tool. Invocation builds a JSON Schema from the declared parameters and rejects missing, mistyped, or unknown arguments. It then resolves the Session sandbox policy, uses shared escalation approval when the configured mode is wider, confines the exact argv when the mode is confined, and spawns it through `ctx.subprocess`.

The provider receives the caller’s abort signal fused with a configured deadline. Both paths terminate the provider-managed process range, and the call waits for that range before returning. Each output stream retains at most `maxOutputBytes`; overflow fails the call rather than returning silently truncated analysis. Spawn errors retain `SubprocessError`; sandbox failures retain `SandboxUnavailableError`; adapter failures use `CryptanalysisToolError` codes `CRYPTANALYSIS_INVALID_CONFIG`, `CRYPTANALYSIS_TIMEOUT`, `CRYPTANALYSIS_EXIT_NONZERO`, `CRYPTANALYSIS_OUTPUT_LIMIT`, `CRYPTANALYSIS_TERMINATED`, `CRYPTANALYSIS_PROCESS_FAILED`, or `CRYPTANALYSIS_SANDBOX_DENIED`. The tool registry logs every model-visible call, argument, and result through its normal Session path.

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Schema, validation, tool registration, argv binding, approval, confinement, and process lifecycle |
| [`src/error.ts`](src/error.ts) | Stable structured failure class and codes |
| [`examples/deterministic-helper.mjs`](examples/deterministic-helper.mjs) | Offline deterministic command used only as a configuration example and test fixture |
| [`tests/tool-cryptanalysis-local.spec.ts`](tests/tool-cryptanalysis-local.spec.ts) | Success, input validation, permissions, environment, output, timeout, cancellation, and load-failure coverage |
| [`tests/pqagent-loader.spec.ts`](tests/pqagent-loader.spec.ts) | Real Loader composition of the PQAgent overlay, argv mapping, sandbox modes, and missing executable or directory rejection |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Cryptanalysis integration guide](../../../docs/user/guide/cryptanalysis.md) — team inputs, deployment, security, and cloud execution.
- [Subprocess subsystem](../../../docs/subsystems/subprocess.md) — managed ranges, bounded capture, and environment scrubbing.
- [Sandbox subsystem](../../../docs/subsystems/sandbox.md) — confinement modes and runner behavior.

-----

<a id="model-experience"></a>
## Model Experience

### Tool declaration

#### What the model sees

One direct tool per configured entry, with exactly the configured name, description, and scalar parameter descriptions. The model cannot see executable paths, environment values, or approval implementation details.

#### Token effect

The configuration owner controls schema size through names, descriptions, and parameter count. Every configured tool is listed whenever the plugin is visible to the calling scope.

#### KV Cache effect

Prefix-stable while names, descriptions, parameter declarations, and visibility stay unchanged. Editing tool configuration or reloading the plugin can invalidate reuse from the first changed schema token.

### Tool results

#### What the model sees

A successful call returns one JSON text block with `exitCode`, `stdout`, and `stderr`, each output stream bounded by `maxOutputBytes`. Argument problems report `ToolArgsError`; execution failures report the structured names and codes listed under implementation. A cancelled call reports the shared tool cancellation failure.

#### Token effect

Each stream can add up to `maxOutputBytes`, plus a fixed JSON wrapper or error diagnostic, and remains in Session history until compaction.

#### KV Cache effect

Append-only; results follow the reusable request prefix and do not invalidate existing KV Cache entries.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- Parameters support only scalar string, integer, number, and boolean values; arrays, files, JSON objects, and stdin payloads need a dedicated adapter.
- The adapter runs on the local host and does not forward commands to a selected remote execution host.
- Environment values come from the server process; a secret store integration is not implemented.
- The packaged helper is an example, not a cryptanalysis capability.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
