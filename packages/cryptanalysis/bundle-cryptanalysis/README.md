---
description: "Add the bundled cryptanalysis skills to the default Web profile and ship an opt-in PQAgent tool overlay for prepared containers."
kind: "package-bundle"
---

# @deepseek-ai/dsh-bundle-cryptanalysis

English | [中文](README.zh.md)

## Summary

The default Web profile includes this layer, so 12 bundled PQAgent skills covering 11 families are discoverable without changing the core bundles. The local command adapter is inserted disabled because no universal executable path or workspace applies. For a PQAgent container, apply the shipped `pqagent.patch.yml` overlay to enable `pqagent_doctor` and `pqagent_read_pdf`; the overlay remains opt-in and contributes no tools to the default composition.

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

New `web` profiles include `@deepseek-ai/dsh-bundle-cryptanalysis` after `@deepseek-ai/dsh-web-app`. The skill row is enabled and scans the 12 packaged directories. The command adapter row is inserted disabled because this bundle does not choose a deployment's executable paths, working directory, limits, or permissions.

For a prepared PQAgent container, apply the opt-in overlay from a source checkout after the default Web bundles:

```sh
crypto-harness --profile web \
  --patch packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml
```

The installed package exports the same file as `@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml`. From a project or profile that can resolve the installed package:

```sh
crypto-harness --profile web \
  --patch "$(node -p "require.resolve('@deepseek-ai/dsh-bundle-cryptanalysis/pqagent.patch.yml')")"
```

The overlay enables `pqagent_doctor` with read-only permission and `pqagent_read_pdf` with workspace-write permission. It requires `pqagent` and `pqagent-read-pdf` on `PATH` and an existing working directory from `PQAGENT_WORKSPACE`, defaulting to `/workspace/results`. Set the variable to an existing absolute directory before launch; a missing executable or directory fails the adapter row without registering either tool.

The default skill row reads packaged assets. To use the PQAgent image's skill directory instead, apply a later row config with `skill-cryptanalysis.assetRoot: /opt/pqagent/skill-release/skills`. The [cryptanalysis integration guide](../../../docs/user/guide/cryptanalysis.md) owns the container contents, tool behavior, and security requirements.

To remove cryptanalysis from a deployment, later-patch both row ids:

```yaml
- id: skill-cryptanalysis
  disabled: true
- id: tool-cryptanalysis-local
  disabled: true
```

Pass that overlay with `crypto-harness --profile web --patch /path/to/cryptanalysis-disabled.patch.yml`.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

[`cordis.patch.yml`](cordis.patch.yml) is the bundle's declared patch and inserts two top-level rows. `skill-cryptanalysis` is active and contributes the 12 packaged skills. `tool-cryptanalysis-local` is inserted disabled, so the default composition has no configured commands. The bundle has no runtime service; loaded rows own all behavior, logging, permissions, and cleanup.

[`pqagent.patch.yml`](pqagent.patch.yml) is an exported and published additional file, not the `dsh.bundle.patch` target. It targets the existing `tool-cryptanalysis-local` row, sets `disabled: false`, and replaces its complete configuration with the doctor and PDF tools. Because the bundle declaration names only `cordis.patch.yml`, profiles never load the PQAgent overlay implicitly.

| File | Role |
|---|---|
| [`cordis.patch.yml`](cordis.patch.yml) | Default Web rows for the skill provider and disabled command adapter |
| [`pqagent.patch.yml`](pqagent.patch.yml) | Opt-in PQAgent container tool configuration |
| [`tests/bundle-cryptanalysis.spec.ts`](tests/bundle-cryptanalysis.spec.ts) | Default Web membership, unchanged default rows, package publication, and overlay presence |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Cryptanalysis integration guide](../../../docs/user/guide/cryptanalysis.md) — container setup, overlay use, and security.
- [Cryptanalysis package group](../README.md) — provider, adapter, and bundle responsibilities.
- [Cryptanalysis subsystem](../../../docs/subsystems/cryptanalysis.md) — composition, permissions, and execution limits.

-----

<a id="model-experience"></a>
## Model Experience

Indirectly, through the skill provider and any enabled local tool configuration, the model receives the catalog and tool schemas owned by those mounted rows.

#### KV Cache effect

Enabling, disabling, or reconfiguring a row changes its contributed skill catalog or tool definitions. Such a change can invalidate reuse from the first changed model-visible prompt or schema token.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- The PQAgent overlay requires an external container image that provides `pqagent`, `pqagent-read-pdf`, the runtime, and the analysis toolchain; this bundle ships no binaries.
- `PQAGENT_WORKSPACE` must name an existing absolute directory when the overlay loads.
- The local adapter supports only scalar arguments; complex skill commands stay shell-invoked and follow the shell tool's policy.
- Local execution shares the Harness OS user across browser users; hard isolation requires per-user processes, OS users, or containers.
- Existing profiles created before this bundle entered the shipped template keep their saved bundle list; add the package to that profile or copy the two default rows into its patch.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
