---
description: "Dependency-free Crypto Harness product names, compatibility names, palette colors, and asset paths shared by Host and Client code."
kind: "package-library"
---

# @deepseek-ai/dsh-brand-config

English | [中文](README.zh.md)

## Summary

`dsh-brand-config` provides one frozen `BRAND` value for Crypto Harness product naming, command and environment prefixes, home and workspace directory names, visual palette colors, and source asset paths, plus the shared reader for current and compatibility environment names. Host and Client packages read those fields instead of repeating literals. The module imports no Node builtins and registers nothing, so browser bundles and host processes can consume the same constants.

## Table of Contents

- [Use this package](#use-this-package)
- [Understand the implementation](#understand-the-implementation)
- [Further Exploration](#further-exploration)
- [Known Limitations and Deferred Work](#known-limitations-and-deferred-work)
- [Dev Note](#dev-note)

-----

<a id="use-this-package"></a>
## Use this package

Import `BRAND` when a package needs the current product name, command name, environment prefix, home directory name, workspace plugin directory name, palette color, or brand asset path.

```ts
import { BRAND, type BrandConfig } from '@deepseek-ai/dsh-brand-config'

const productName: BrandConfig['displayName'] = BRAND.displayName
```

The `legacyCliName`, `legacyEnvPrefix`, `legacyHomeDirName`, and `legacyWorkspacePluginDirName` fields provide the compatibility values for migration code and notices. Legacy values are not replacement targets for newly rendered copy.

The `assets` field gives the repository-relative path of the logo mark derived from `assets/crypto-logo-white.jpg`. A consuming application maps it to its own deployment location.

Use `readBrandEnv(env, suffix)` for a user-visible setting that has both `CRYPTO_*` and legacy `DSH_*` names. The current name wins; a missing or whitespace-only current value falls back to the legacy name. The result preserves the exact value and names the selected variable, so a caller can report or validate the source without repeating the prefix rule.

```ts
import { readBrandEnv } from '@deepseek-ai/dsh-brand-config'

const selected = readBrandEnv(process.env, 'HOME') // CRYPTO_HOME, else DSH_HOME
```

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The package defines readonly literal interfaces for the palette, asset paths, and product identity. `BRAND`, `BRAND.palette`, and `BRAND.assets` are frozen at runtime, so a JavaScript consumer cannot mutate shared identity after module evaluation.

### Source map

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Frozen brand identity, compatibility names, palette, and asset paths |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Brand decision record](../../../BRAND.md) — product naming, positioning, and visual decisions.
- [Brand surface inventory](../../../docs/brand-surface-inventory.md) — audited user-visible surfaces and replacement strategy.
- [Brand asset generator](../../../scripts/derive-brand-assets.py) — deterministic icon and logo mark derivation.

-----

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- **No deployment policy** — the package selects values supplied through environment-name compatibility but does not read filesystem state, validate paths, or choose which settings a deployment exposes.
- **Asset paths are source paths** — the package does not bundle images or resolve deployment URLs.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
