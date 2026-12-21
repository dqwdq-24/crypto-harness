---
description: "Ship and discover the 12 PQAgent cryptanalysis skills from package assets or a configured absolute root."
kind: "package-reference"
---

# @deepseek-ai/dsh-skill-cryptanalysis

English | [中文](README.zh.md)

## Summary

Make cryptanalysis `SKILL.md` instructions available to the shared skill catalog from package assets or a deployment-owned directory. This package ships 12 PQAgent skills covering 11 families, including canonical lattice and the legacy attice alias; each skill keeps its references, scripts, examples, tests, report templates, and agent metadata together. The catalog exposes summaries for discovery and loads bodies only when invoked. Set `assetRoot` when the deployment owns an approved skill tree, and provide the external analysis tools separately.

## Table of Contents

- [Use this package](#use-this-package)
- [Bundled skills](#bundled-skills)
- [Understand the implementation](#understand-the-implementation)
- [Further Exploration](#further-exploration)
- [Model Experience](#model-experience)
- [Known Limitations and Deferred Work](#known-limitations-and-deferred-work)
- [Dev Note](#dev-note)

-----

<a id="use-this-package"></a>
## Use this package

Mount the plugin beside a skill registry and the skill tool. The generated [configuration catalog](../../../docs/config-catalog.md#deepseek-aidsh-skill-cryptanalysis) owns every field and constraint.

```yaml
- name: '@deepseek-ai/dsh-skill'
- name: '@deepseek-ai/dsh-skill-cryptanalysis'
  config:
    assetRoot: /opt/pqagent/skill-release/skills
- name: '@deepseek-ai/dsh-tool-skill'
```

Each direct child directory of `assetRoot` is one skill and must contain `SKILL.md`. Its frontmatter `name` must match the directory, `description` is required, and `whenToUse`, `disable-model-invocation`, `user-invocable`, and `metadata` follow the same skill loader contract as filesystem skills. Omit `assetRoot` to use the assets packaged with this plugin. Relative references in a loaded body resolve from that skill's directory.

Set `assetRoot` to an absolute directory such as `/opt/pqagent/skill-release/skills` to replace the packaged list for this provider. Do not place reference directories directly under `assetRoot`; every direct child must be a valid skill folder. Restart the application or reload the plugin after changing packaged assets when HMR does not reload the package.

<a id="bundled-skills"></a>
## Bundled skills

The package includes 12 skill directories from the PQAgent Skills 2026.10.20 release, covering 11 families:

| Family | Bundled skill directory |
|---|---|
| Lattice | `lattice-cryptography-security-skill` (canonical), `attice-cryptography-security-skill` (legacy alias) |
| Code-based | `code-based-cryptography-security-skill` |
| Hash | `hash-cryptography-security-skill` |
| HQC | `hqc-security-assessment-skill` |
| Isogeny | `isogeny-cryptography-security-skill` |
| MPC-in-the-head | `mpc-in-the-head-security-skill` |
| Multivariate | `multivariate-cryptography-security-skill` |
| Post-quantum key exchange | `post-quantum-key-exchange-security-skill` |
| Symmetric | `symmetric-cryptography-security-skill` |
| UOV | `uov-security-assessment-skill` |
| Formal verification | `crypto-paper-formal-verifier` |

The two lattice directories contain the same instructions; only the frontmatter `name` differs so both historical spellings resolve. All 12 `SKILL.md` files have non-empty descriptions and omit invocation restrictions, so every bundled skill is available to both model and user invocation.

The package preserves the upstream methodology, report contracts, fixtures, references, scripts, examples, tests, integrations, and agent metadata. Only three Python helpers differ from the release: the symmetric skill's `check_docker.py` and `check_toolchain.py` resolve the runtime through `PQAGENT_ROOT` with `/opt/pqagent` default, and the formal verifier's `check_formal_tools.py` resolves `source-manifest.json` through the same variable with an explicit source-history fallback. The cache-free package omits `__pycache__`, `.pytest_cache`, `.tmp_render_check`, and `.DS_Store`.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The provider lists direct directories in sorted order and reads each `SKILL.md` during catalog discovery and again on load. Valid files become bundled candidates with the skill registry's standard bundled rank, a directory resource base, and invocation controls from frontmatter. Invalid or missing files are omitted with one log warning per distinct failure; transient filesystem failures make the catalog incomplete so the registry can retry.

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Config schema, frontmatter validation, provider registration, discovery, and loading |
| [`assets/lattice-cryptography-security-skill/SKILL.md`](assets/lattice-cryptography-security-skill/SKILL.md) | Example entry point for the 12 bundled skill trees and their relative resources |
| [`tests/skill-cryptanalysis.spec.ts`](tests/skill-cryptanalysis.spec.ts) | Catalog discovery, body loading, alternate roots, disposal, configuration, and adapted Python helper tests |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Skill subsystem](../../../docs/subsystems/skills.md) — provider discovery, precedence, catalog publication, and loading semantics.
- [Cryptanalysis integration guide](../../../docs/user/guide/cryptanalysis.md) — container toolchain, `assetRoot`, and deployment workflow.
- [Cryptanalysis package group](../README.md) — adapter and bundle composition.

-----

<a id="model-experience"></a>
## Model Experience

Indirectly, through the shared skill catalog and `skill` tool, the model discovers all 12 bundled skill summaries and receives each complete body only when that skill is loaded.

#### KV Cache effect

Catalog changes invalidate later skill-catalog messages, while loaded skill bodies append to Session history. Editing one body does not modify already logged results or the stable system prompt.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- The package ships skill instructions and resources, not the Sage, formal-verification, compiler, fuzzing, or PDF tools that the skills invoke.
- The adapted runtime and manifest lookups default to `/opt/pqagent`; deployments using another root must provide the required files and set `PQAGENT_ROOT`.
- The legacy attice directory intentionally duplicates the canonical lattice family for spelling compatibility.
- Direct child directories are the only discovery layout; nested recursive skill trees are not supported.
- Resource directories are read from the local filesystem and are not copied into a remote execution host.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
