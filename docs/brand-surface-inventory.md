---
description: "Audited Crypto Harness user-visible brand surfaces, reviewed residual mentions, replacement strategy, asset landing points, and audit allowlist rationale."
---

# Crypto Harness brand surface inventory

English | [中文](brand-surface-inventory.zh.md)

## Summary

This reference maps the user-visible files that carry product identity and records the legacy mentions that remain in the current tree. It covers CLI output, Web metadata, Client UI copy, model-facing plugin-manager descriptions, user documentation, and package metadata. The reviewed baseline in [`scripts/brand-surfaces.baseline.json`](../scripts/brand-surfaces.baseline.json) records 93 non-allowlisted mentions across 3,662 scanned surface files; 74 candidates are allowlisted. CLI, Web, Client UI, model-tool descriptions, user documentation, the edited core prompt sources, and package metadata use the Crypto Harness identity; the remaining mentions name compatibility paths, Desktop-owned metadata, or retained provider integrations.

## Table of Contents

- [Audit scope and categories](#audit-scope-and-categories)
- [Legacy rules and exemptions](#legacy-rules-and-exemptions)
- [Reviewed residual mentions](#reviewed-residual-mentions)
- [Replacement strategy](#replacement-strategy)
- [Brand assets and token landing points](#brand-assets-and-token-landing-points)
- [Operating the audit](#operating-the-audit)

-----

<a id="audit-scope-and-categories"></a>
## Audit scope and categories

The scanner discovers tracked and non-ignored files through Git, classifies each file into one category, and applies explicit path allowances before reading content. Source files are parsed as string literals, template text, and JSX text so imports, declarations, and comments do not count as rendered copy. JSON files inspect string values; package manifests inspect only description, display name, title, keywords, and executable names. Markdown, HTML, SVG, YAML, and remaining text files are scanned as visible text, with CSS and HTML comments masked.

| Category | Scanned paths | Content covered | Replacement owner | Current baseline |
|---|---|---|---|---|
| `cli-source` | `apps/cli/src/**` | Help text, usage examples, diagnostics, logs, and profile template text | Phase 2 | 0 mentions in 0 of 12 files |
| `web-app` | `apps/web/index.html`, `apps/web/public/**`, `apps/web/src/**` | HTML titles and meta tags, Web manifest, public icons, Web entry copy | Phase 3 | 0 mentions in 0 of 8 files |
| `client-ui` | `packages/client/*/src/**`, `packages/client/*/locale/**`, `packages/client/*/locales/**` | Localized UI dictionaries, React copy, visible CSS content | Phase 3 | 0 mentions in 0 of 2,290 files |
| `model-tool-descriptions` | `packages/boot/plugin-manager/src/tools.ts` | Model-facing tool descriptions and next-step guidance | Phase 2 | 0 mentions in 0 of 1 file |
| `user-docs` | Root `README*.md`, package README pairs, `docs/user/**`, generated CLI/tool catalogs, website source excluding tests and generated output | Product names, command examples, configuration paths, provider guidance | Phase 5 | 111 mentions in 32 of 908 files |
| `package-metadata` | `apps/*/package.json`, `packages/*/*/package.json` visible fields | Package descriptions, display names, keywords, and executable command names | Phases 2 and 3 | 2 mentions in 2 of 432 files |

Internal npm names under `@deepseek-ai/*`, repository and dependency metadata, Cordis configuration keys, protocol fields such as `engines.dsh` and `dsh.bundle`, and internal `DSH_*` environment identifiers stay outside the replacement scope. They are implementation identifiers rather than product copy.

-----

<a id="legacy-rules-and-exemptions"></a>
## Legacy rules and exemptions

[`scripts/verify-brand-surfaces.ts`](../scripts/verify-brand-surfaces.ts) reports six legacy rules. Technical masking runs before matching, so internal package identifiers, provider variables, provider endpoints, and upstream attribution do not become findings.

| Rule | Reported content | Narrow exemption |
|---|---|---|
| `deepseek-harness` | `DeepSeek Harness` in visible copy | Exact `built on DeepSeek Harness` attribution and upstream repository links |
| `deepseek` | Human-readable `DeepSeek` product or account copy | `@deepseek-ai/*` package identifiers, `DEEPSEEK_*` provider variables, `deepseek.com` provider endpoints, and allowlisted provider packages |
| `legacy-dsh-label` | Standalone uppercase `DSH` shown as the product name | `DSH_*` internal environment identifiers and package or protocol identifiers |
| `legacy-cli-command` | Standalone lowercase `dsh` used as a command | Package names, dotted configuration fields, hyphenated identifiers, and `dsh-resource://` addresses |
| `legacy-cli-path` | Displayed `~/.dsh`, `$HOME/.dsh`, or `.dsh-created-plugins` paths | None; compatibility and Desktop cleanup documentation records old paths as reviewed baseline residuals |
| `legacy-env-display` | Displayed `$DSH_*` or `%DSH_*%` shell variables | None; raw `DSH_*` identifiers inside technical configuration remain masked, and Python runtime documentation records its current legacy home variable as a residual |

Path allowances are file-scoped and justified in `BRAND_SURFACE_ALLOWLIST`. `LICENSE` and `THIRD_PARTY_NOTICES.md` retain upstream copyright and attribution. `.agents/notes/archived/**` is frozen history. Test directories, fixtures, test data, snapshots, compiled output, and generated website output are not product copy. The two inventory files name legacy terms as audit data. Exact-path allowances cover retained DeepSeek model, API, account, search, speech, and chat-import provider documentation and package manifests; the upstream powered-by-DSH attribution badge packages; the upstream reminder wire format; upstream license attribution; selectable web-search provider labels; and non-rendered upstream artwork provenance. Product copy in those files uses Crypto Harness, and only the provider names remain.

The audit does not add entries to the baseline automatically. The baseline is a reviewed inventory that may only shrink through `--prune` after a change removes old mentions, and reviewers reject new allowances that hide current product copy.

-----

<a id="reviewed-residual-mentions"></a>
## Reviewed residual mentions

The 93 baseline mentions are reviewed residuals rather than unreplaced product branding. CLI source, Web metadata, Client UI, model-tool descriptions, generated CLI help, the edited core prompt sources, and the tool catalog have no non-allowlisted mentions.

| Residual group | Key files | Why it remains |
|---|---|---|
| CLI compatibility alias and fallback | `README.md`, `README.zh.md`, `apps/cli/package.json` | `dsh` remains a supported compatibility executable, and the README explains the legacy `~/.dsh` fallback. |
| Desktop-owned metadata and documentation | `apps/desktop/package.json`, `docs/user/guide/desktop-uninstall-cleanup.*`, `docs/user/guide/computer-use-mcp.*` | Desktop packaging and metadata are owned by the Desktop team; the guide and menu label match current Desktop builds. See the [Desktop brand handoff](desktop-brand-handoff.md). |
| Computer Use helper names | `docs/user/guide/computer-use.*`, `packages/computer-use/cua-macos/README.md`, `packages/computer-use/cua-mcp/README.md`, `packages/computer-use/app-cast/README.md` | The signed helper app and macOS permission entry are still named `DSH Computer Use` in code. |
| Technical manifest keys | `docs/user/develop/basic/publish.*`, `docs/user/guide/plugin-market.*`, `packages/util/package-manifest/README.md`, `packages/bundle/base/README.md` | JSON and YAML examples document the `dsh` manifest key, which is a protocol identifier rather than product copy. |
| Python SDK runtime | `docs/user/guide/python-sdk.*` | The Python runtime wheel still installs `dsh` and requires `DSH_HOME`; the guide remains accurate to that runtime. |
| Retained upstream provider and attribution references | Provider READMEs and manifests listed by `BRAND_SURFACE_ALLOWLIST` | DeepSeek names the optional upstream provider, account, search, speech, or attribution asset; product copy uses Crypto Harness. |

-----

<a id="replacement-strategy"></a>
## Replacement strategy

Consumers import `BRAND` from [`@deepseek-ai/dsh-brand-config`](../packages/util/brand-config/README.md) and use `displayName`, `shortName`, `shortCode`, `cliName`, `envPrefix`, `homeDirName`, `workspacePluginDirName`, `positioning`, `palette`, and `assets` as the single source for replacement copy. The `legacy*` fields exist for compatibility reads and migration notices.

Phase 2 replaces CLI help, diagnostics, executable metadata, and model-facing plugin-manager copy with `BRAND.cliName`, `BRAND.displayName`, and `BRAND.envPrefix`. It preserves `dsh` as a compatibility command and `DSH_*` reads behind the centralized compatibility layer.

Phase 3 replaces Web titles, manifest fields, icons, Client locale copy, and theme tokens. It reads `BRAND` and `assets/brand` rather than repeating colors, names, or paths. The workspace plugin directory uses `BRAND.workspacePluginDirName` while existing `.dsh-created-plugins` data remains readable through migration code.

Phase 5 updates user documentation, package READMEs, and website source. Product names and commands become Crypto Harness and `crypto-harness`; command explanations keep the compatibility alias only where users need migration guidance. MIT attribution and the permitted `built on DeepSeek Harness` statement remain intact.

Phase 7 replaces DeepSeek account onboarding and sign-in surfaces with the provider-neutral authentication flow. DeepSeek model and search providers remain selectable providers, and their technical package, environment, endpoint, and attribution references stay allowed.

Each phase runs `pnpm run verify-brand-surfaces` after its edits and removes resolved baseline entries with `--prune`. The current baseline retains the 93 reviewed residuals above; `pnpm run verify-brand-surfaces --strict` reports them while they remain, and the follow-up code, Desktop, and Python runtime changes can remove them.

-----

<a id="brand-assets-and-token-landing-points"></a>
## Brand assets and token landing points

The canonical logo source is `assets/crypto-logo-white.jpg`; the earlier pixel PNGs remain unchanged in `assets/` but are unused for UI branding. `scripts/derive-brand-assets.py` verifies the JPG SHA-256 digest, crops the centered ring with small padding, and writes the derived files under `assets/brand` using smooth LANCZOS scaling on the white logo background.

| Derived asset | Dimensions | Role |
|---|---|---|
| `assets/brand/mark.png` | 512 × 512 | Cropped `crypto-logo-white.jpg` mark for brand placements and future Desktop reuse |
| `assets/brand/favicon-32.png`, `assets/brand/favicon-48.png` | 32 × 32, 48 × 48 | Browser favicons derived from the cropped logo |
| `assets/brand/icon-192.png`, `assets/brand/icon-512.png`, `assets/brand/apple-touch-icon.png` | 192 × 192, 512 × 512, 180 × 180 | Square app icons derived from the cropped logo |
| `assets/brand/icon-maskable-512.png` | 512 × 512 | Maskable icon with the cropped logo centered inside the safe zone on the white logo background |

The runtime palette lives in `BRAND.palette`: `darkBackground` (#181A1C), `primaryBlue` (#7EA0DD), `lightBlueStart` (#91B2E8), `lightBlueEnd` (#D3E1FD), `logoGrayLight` (#B9B9B9), and `logoGrayDark` (#757575). Phase 3 maps these values into `packages/client/ui-theme`, `packages/client/ui-brand-official`, `apps/web/index.html`, and `apps/web/public/manifest.webmanifest`; Desktop reuses the same package and asset paths as listed in the [Desktop brand handoff](desktop-brand-handoff.md).

The generator derives every asset from the raster `crypto-logo-white.jpg`; Web code wraps the 48px favicon in an SVG container for link consistency. Re-run the generator with `python3 scripts/derive-brand-assets.py` and verify it with `python3 scripts/derive-brand-assets.py --check`.

-----

<a id="operating-the-audit"></a>
## Operating the audit

`pnpm run verify-brand-surfaces` is the baseline-aware check and also runs in the shared hygiene and static CI aggregates. It prints scanned-file totals, per-category and per-rule counts, and the recorded, new, and stale baseline counts. It exits nonzero when a new non-allowlisted mention appears without a baseline entry.

`pnpm run verify-brand-surfaces --report` prints every current non-allowlisted mention with file, line, rule, and excerpt. `pnpm run verify-brand-surfaces --strict` exits nonzero while any non-allowlisted mention remains, regardless of baseline records. `pnpm run verify-brand-surfaces --prune` rewrites the baseline without stale entries only after the check finds no new mention.

The scan and allowlist tests run with `pnpm exec vitest run scripts/verify-brand-surfaces.spec.ts packages/util/brand-config/tests/brand-config.spec.ts`.
