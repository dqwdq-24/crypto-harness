# Crypto Harness rebrand report

English | [中文](crypto-harness-rebrand-report.zh.md)

## Scope and architecture

Crypto Harness is the team's cryptanalysis agent harness. This report closes the rebrand and capability-integration work planned in [`PLAN.md`](../PLAN.md) and records the final Web regression evidence. It covers the Harness Web target, the extendable authentication and API-management seam, cryptanalysis plugin packages, public documentation, and the compatibility layer. Desktop packaging remains owned by the Desktop team.

The product keeps three separately owned modules: the Harness owns browser sessions, model selection, model requests, and temporary Host credential use; the API management platform owns registration, quota purchase, gateway URLs, API keys, expiry, and revocation; chat integration belongs outside this repository and does not read Harness cookies or stored model keys. The retained model providers, internal npm scope, protocol fields, and other implementation identifiers remain compatible.

The Web target runs as a cloud-hosted Harness profile reached through a browser. [`@deepseek-ai/dsh-brand-config`](../packages/util/brand-config/README.md) is the shared source for public names, commands, colors, home-directory compatibility, and brand assets. The CLI, Web shell, Client plugins, documentation, audit scripts, authentication plugins, and cryptanalysis packages consume those values or their generated artifacts.

## Completed phases

| Phase | Completed outcome |
|---|---|
| 0 | Cloned the upstream repository with history, established the baseline, recorded the brand decision in [`BRAND.md`](../BRAND.md), and created the rebrand working branch. |
| 1 | Centralized brand constants, derived and verified the supplied logo artwork, added the surface audit and baseline, and documented the reviewed inventory. |
| 2 | Added the `crypto-harness` executable, retained the legacy compatibility alias with a notice, centralized current-first environment and home-path compatibility, and replaced CLI and model-tool copy. |
| 3 | Applied the Web title, manifest, favicons, PWA icons, sidebar mark and name, welcome motif, theme palette, eight-locale Client copy, and explicit default product-isolation controls. |
| 4 | Left Desktop packaging and signing untouched and delivered the reusable shared constants, assets, and [`Desktop brand handoff`](desktop-brand-handoff.md). |
| 5 | Updated root and package documentation, website navigation and metadata, generated catalogs, bilingual pairs, and page inventories while preserving upstream licensing and attribution. |
| 6 | Added `skill-cryptanalysis`, `tool-cryptanalysis-local`, and `bundle-cryptanalysis` with placeholder content, validated configuration, approval, sandbox, bounded process execution, tests, and integration guidance. |
| 7 | Added `crypto-auth`, `llm-crypto-platform`, and `ui-crypto-auth` with `local`, `mock`, and `external` modes, signed cookies, credential lifecycle, model authorization, login UI, account summary, and integration documentation. |
| 8 | Fixed all four known final-gate failures, removed a stale typed-error baseline, corrected browser-only mock sign-in and Remote-stream defects, ran final regression checks, and captured light/dark local and mock Web evidence. |

## Key packages, commands, and modes

| Area | Public package or command | Role |
|---|---|---|
| Brand | `@deepseek-ai/dsh-brand-config`, `assets/brand/` | Shared display names, CLI name, compatibility fields, palette, and derived raster assets. |
| CLI | `crypto-harness`; legacy alias | Launches profiles, manages plugins, inspects configuration, and reports help and startup diagnostics. The alias continues to work and prints one deprecation notice. |
| Web | `apps/web/public/`, `ui-brand-official`, `ui-theme` | Supplies metadata, icons, brand slots, the welcome motif, and semantic light/dark theme tokens. |
| Authentication | `@deepseek-ai/dsh-crypto-auth`, `@deepseek-ai/dsh-client-ui-crypto-auth` | Provides browser sign-in, signed `HttpOnly` sessions, adapter calls, public status, account UI, refresh, and logout. |
| Model bridge | `@deepseek-ai/dsh-llm-crypto-platform` | Authorizes model calls through the signed-in platform credential and reports missing, expired, rejected, or exhausted state without fallback. |
| Cryptanalysis | `@deepseek-ai/dsh-skill-cryptanalysis`, `@deepseek-ai/dsh-tool-cryptanalysis-local`, `@deepseek-ai/dsh-bundle-cryptanalysis` | Loads replaceable skills and exposes configured local commands through the shared tool, approval, sandbox, and subprocess services. |
| Documentation | [`brand-surface-inventory.md`](brand-surface-inventory.md), [`crypto-auth.md`](subsystems/crypto-auth.md), [`cryptanalysis.md`](subsystems/cryptanalysis.md) | Owns the audited surface inventory, authentication contract, and cryptanalysis subsystem reference. |

The CLI keeps `local`, `mock`, and `external` authentication modes. `local` is the default Web composition and preserves launch-token admission; `mock` runs the production cookie, CSRF, session, credential, connection, refresh, and logout flow with deterministic values; `external` requires a mounted adapter and fails loudly when one is absent. `CRYPTO_HOME` takes precedence over the legacy home variable, and the current default home is `~/.crypto-harness` with a read fallback to existing legacy data.

## Brand assets and theme

The current canonical logo source is `assets/crypto-logo-white.jpg`; the earlier pixel PNG inputs remain in `assets/` but are no longer used for UI branding. [`derive-brand-assets.py`](../scripts/derive-brand-assets.py) verifies the JPG digest and produces the mark, favicon, Apple touch icon, and ordinary and maskable PWA icons under `assets/brand/`. The sidebar and welcome hero render the ring logo, and the blank home carries only a decorative lattice without a wordmark image.

| Token | Value | Use |
|---|---|---|
| Dark background | `#181A1C` | Primary dark canvas and wordmark background |
| Light background | `#F6F8FC` | Neutral light canvas in the cool blue-gray family |
| Primary blue | `#7EA0DD` | Primary accent and sign-in action |
| Light blue range | `#91B2E8` to `#D3E1FD` | Gradient highlights and brand details |
| Logo grays | `#B9B9B9`, `#757575` | Light and dark logo-mark treatments |

The browser smoke observed these exact token values on the rendered document, the `#181A1C` active dark canvas, and the `#F6F8FC` active light canvas.

## Verification evidence

All repository commands ran from `/home/xuanzhi/code/crypto-harness` with the supplied Node toolchain and pnpm entry point. Times are wall-clock seconds from the final runs recorded for this phase.

| Command | Result | Time |
|---|---|---|
| `$PNPM run typecheck` | PASS: 5 gates | 13.58 s |
| `$PNPM run build:artifacts` | PASS: 8 gates, including Web build | 19.97 s |
| `$PNPM run build:check` | PASS: 2 aggregate checks | 7.90 s |
| `node --import tsx/esm scripts/run-oxlint.ts .` | PASS: repository-wide | 70.18 s |
| `$PNPM run verify-brand-surfaces` | PASS: 0 new mentions | 1.79 s |
| `$PNPM run test:docs` | PASS: 22 gates | 11.43 s |
| `$PNPM run verify-translation-pairing` | PASS: included in the 22-gate run and rerun explicitly | 11.09 s in the aggregate |
| `$PNPM run verify-md-links` | PASS: included in the 22-gate run and rerun explicitly | 10.11 s in the aggregate |
| `$PNPM run verify-md-wrap` | PASS: included in the 22-gate run and rerun explicitly | 9.81 s in the aggregate |
| `$PNPM run verify-doc-budgets` | PASS: included in the 22-gate run and rerun explicitly | 0.76 s in the aggregate |
| `$PNPM run verify-typed-errors` | PASS: no unaccepted built-in errors; 4,380 recorded legacy uses | 2.80 s |
| `$PNPM run verify-package-paths` | PASS: 8,777 files checked | 0.85 s |
| `$PNPM run verify-runtime-closure` | PASS: 5 presets, 206 workspace packages | 0.47 s |
| `$PNPM run verify-subsystem-pages` | PASS: 58 groups, 53 linked, 5 exempt | 0.56 s |
| `$PNPM run verify-client-ui-i18n` | PASS: 1,630 Client UI files | 1.54 s |
| `$PNPM run verify-export-jsdoc` | PASS | 4.86 s |
| `$PNPM run verify-no-unknown-casts` | PASS: no new assertions | 7.85 s |
| `$PNPM run verify-client-packages` | PASS: 83 Client packages | 10.71 s |
| `$PNPM run verify-package-dependencies` | PASS: 121 packages | 8.19 s |
| `$PNPM run verify-package-meta` | PASS | 1.77 s |
| `$PNPM run verify-config-catalog` | PASS: 3 artifacts current | 2.04 s |
| `$PNPM run verify-cordis-catalog` | PASS: 143 files or regions current | 10.49 s |
| `$PNPM run verify-cli-help` | PASS: 9 help pages | 2.94 s |
| `$PNPM run verify-tool-catalog` | PASS | 1.65 s |
| `$PNPM run verify-plugin-packages` | PASS | 1.83 s |
| `$PNPM run verify-tsconfig-paths` | PASS | 0.59 s |
| `git diff --check` | PASS | checked after final edits |

Targeted Vitest runs covered the changed behavior without claiming the full unit or snapshot suites:

| Suite | Files | Tests | Time |
|---|---:|---:|---:|
| Crypto auth, Crypto Platform LLM, Crypto account UI, and Web-app package tests | 18 | 114 passed | 3.81 s |
| Cryptanalysis skill, command adapter, and bundle tests | 3 | 18 passed | 2.04 s |
| CLI args/plugin/profile boot, home paths, app-boot errors, and official install target | 8 | 260 passed | 1.39 s |
| Brand audit and brand-config tests | 2 | 15 passed | 1.01 s |
| Affected Client locale, theme, brand, settings, model selection, conversation, entry, plugin-manager, and recommendation suites | 129 | 2,370 passed | 18.77 s |
| Built CLI end-to-end suite under the offline pnpm verification shim | 1 | 41 passed, 1 skipped | 37.89 s |

The targeted UI run initially found one Phase 7 integration failure: the account badge used a full-round radius without `corner-shape: round`. The badge now pairs both declarations, and the rerun passed all 2,370 tests. The typed-error cleanup added package-specific `AppBootError`, `HeadlessError`, `CliError`, and a new `PluginManagerError` code for expected failures; exhaustive switches and aggregate cleanup failures use local documented plain-error exceptions. All 49 stale typed-error baseline entries were pruned without adding entries.

The built CLI suite requires the pnpm executable on PATH. The supplied toolchain exposes pnpm only through its JavaScript entry point, so the raw test command returned exit 127. A temporary `/tmp` shim using that entry point, the supplied offline store, and `--store-dir /tmp/crypto-harness-pnpm-store` let the real built binaries complete the suite; no repository file depends on that shim. An offline lockfile-only install could not complete its supply-chain metadata check (`ERR_PNPM_NO_OFFLINE_META` for `@hono/node-server`), but the frozen install recognized the synchronized lockfile as current and refused only that same missing metadata check. The affected importer entries were synchronized with the manifests, and dependency, runtime-closure, package, Client, and tsconfig checks pass.

The full `test` and `test:snapshot` suites were not run or claimed as passing. The focused suites above, the built-bin suite, the final gates, and the real-browser smoke provide the Phase 8 regression evidence.

## Live Web smoke

The final smoke used built artifacts, writable temporary `CRYPTO_HOME` directories, `127.0.0.1` listeners, and `/usr/bin/google-chrome` through Playwright. A temporary `xdg-user-dir` shim pointed first-use Documents creation at `/tmp` so the sandbox did not need access to the real home directory.

Local mode was launched with `node apps/cli/lib/bin.js web --no-open --host 127.0.0.1 --port 43129`. The browser confirmed `Crypto Harness` as the document title and manifest name, `Crypto` as the short name, `#181A1C` and `#F6F8FC` manifest colors, both theme-selected favicon links, three manifest icons, the rendered `512 × 512` mark, the welcome motif, and zero visible forbidden legacy copy. The settings dialog opened, the Appearance control switched to Light, the active background changed from `#181A1C` to `#F6F8FC`, the brand tokens stayed constant, and the authenticated Remote WebSocket stayed open with no page errors or connection retries.

Mock mode was launched with `node apps/cli/lib/bin.js --profile web --patch packages/bundle/web-app/crypto-mock.patch.yml --no-open --host 127.0.0.1 --port 43127 --public-url http://127.0.0.1:43127`. Chrome posted the real same-origin form, followed the CSRF cookie and mock callback, received the signed session cookie, loaded the application, and kept its authenticated Remote WebSocket open through the account view. The account dialog showed `Signed in as Mock user`, `Local mock`, `Model access Ready`, the mock gateway, credential expiry, and `Available · tokens`. The mock API key appeared in neither the rendered document, page HTML, nor cookies. Sign-out returned to the login page and the status endpoint reported authenticated `false`; the WebSocket closed on logout rather than reconnecting.

The browser smoke found and fixed two defects that process-level tests had not detected. The sign-in document now uses `Referrer-Policy: same-origin` in both its response header and meta element so Chrome submits a verifiable same-origin `Origin` instead of `null`; external referrers remain suppressed. The Crypto session verifier now creates an owner Peer with forwarded human interactions enabled, matching the launch-token browser peer and allowing `$events` streams to stay connected.

| Screenshot under `.codex-runs/phase-8/screenshots/` | Verified result |
|---|---|
| `local-home-dark.png` | Dark shell, sidebar pixel mark and name, welcome motif, default workspace, and composer |
| `local-settings-dark.png` | Dark Settings dialog and Appearance controls |
| `local-settings-light.png` | Light Settings dialog after switching the persisted preference |
| `local-home-light.png` | Light shell and welcome motif after closing Settings |
| `mock-login-dark.png` | Crypto wordmark login page with `#181A1C` background, `#7EA0DD` action, and sign-in copy |
| `mock-account-summary.png` | Mock account dialog showing identity, credential readiness, gateway, expiry, and quota while the live connection is healthy |
| `mock-after-logout.png` | Return to the sign-in page after local session revocation |

CLI smoke also confirmed `node apps/cli/lib/bin.js --help` prints the `crypto-harness` usage and current examples, while `node apps/cli/lib/legacy-bin.js --help` prints one deprecation notice and the same primary command help.

## Brand audit

The final success-path audit scanned 3,678 surface files and skipped 74 allowlisted candidates. It found 93 non-allowlisted residual mentions, all 93 already reviewed in the baseline: 0 new and 0 stale. CLI source, Web metadata, Client UI, model-tool descriptions, and package metadata have 0 non-allowlisted hits. The 93 user-document and package-metadata mentions break down as 2 legacy full-product mentions, 8 upstream-provider mentions, 26 uppercase protocol or helper labels, 45 legacy command examples, 8 legacy path displays, and 4 legacy environment displays.

The reviewed rationale remains in [`brand-surface-inventory.md`](brand-surface-inventory.md): compatibility-alias and fallback documentation; Desktop-owned metadata, guides, and helper names; technical manifest keys; the Python runtime's still-current historical command and environment contract; and retained upstream provider or attribution references. Phase 8 added no allowlist entries and no baseline entries. All normal Web, Client, CLI source, and model-tool surfaces remain clean.

## Remaining handoffs

1. **Real authentication and API-management integration.** The adapter owner must supply and implement the provider plugin described in the [`crypto-auth external integration checklist`](subsystems/crypto-auth.md#external-integration-checklist): registration and sign-in protocol, callback and session verification, logout or revocation, gateway URL and API-key response fields, refresh and quota semantics, model wire protocol and catalog, trusted origins and TLS handling, and multi-user session selection. No production endpoint is invented here; `external` mode fails loudly until that adapter is mounted.
2. **Cryptanalysis container deployment.** The 12 PQAgent skills are bundled and `bundle-cryptanalysis/pqagent.patch.yml` provides the opt-in doctor and PDF-reader tools. Production deployment still needs an image with the required analysis toolchain, Poppler and Tesseract language data, an existing workspace volume, an approved network policy, and a Node runtime compatible with this checkout (`^24.22.3 || >=26.13.1`); the reference image currently uses Node 22.22.2. Operators must choose packaged skills or the image's `assetRoot`, then verify readiness with `pqagent doctor`.
3. **Desktop ownership.** The Desktop team must apply the shared constants and assets and complete its packaging, signing, updater, installer, window, tray, menu, and Desktop-specific metadata changes listed in the [`Desktop brand handoff`](desktop-brand-handoff.md). This rebrand did not modify `apps/desktop`.
4. **Python SDK and deep identity rename.** The Python runtime still exposes its historical console command and home-variable contract, and internal package, environment, and repository identifiers retain their compatibility names. The optional Phase F rename remains deferred until a separately planned codemod, lockfile regeneration, compatibility migration, and full test cycle is approved.
5. **Multi-instance and hard per-user isolation.** The in-process ownership and Remote access policy in [`crypto-tenant`](subsystems/crypto-tenant.md) separates browser users on one Host, but agents and credentials still share one OS user. Hard isolation requires one container or Host per user with separate OS users and credential stores. Before horizontal scaling, deployments must also provide sticky routing from sign-in start through callback or a shared adapter transaction store, a shared credential store and signing-key lifecycle, consistent Secure-cookie and trusted-origin configuration behind TLS proxies, and coordinated revocation and rotation. The [`crypto-tenant`](subsystems/crypto-tenant.md#known-limitations), [`crypto-auth`](subsystems/crypto-auth.md#known-limitations), and [`public deployments`](user/guide/public-deployments.md) pages own these constraints.

## Completion boundary

No changes were made under `LICENSE`, `THIRD_PARTY_NOTICES.md`, `.agents/notes/archived/**`, or `apps/desktop/**`; the final protected-path check and `git diff --check` were clean. The rebrand is complete for the Web target described in the plan, with the five external or separately owned handoffs above.
