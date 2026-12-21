# Desktop brand handoff

English | [中文](desktop-brand-handoff.zh.md)

## Scope

This handoff records the Crypto Harness brand inputs that Desktop can reuse and the Desktop-owned changes that remain for the Desktop team. It does not change `apps/desktop` packaging, signing, update metadata, or product metadata.

## Shared brand constants

The shared identity lives in [`@deepseek-ai/dsh-brand-config`](../packages/util/brand-config/README.md), in `packages/util/brand-config`. Import `BRAND` instead of repeating strings or colors:

- `displayName` (`Crypto Harness`), `shortName` (`Crypto`), `shortCode` (`CH`), and `cliName` (`crypto-harness`).
- `envPrefix` (`CRYPTO_`) and `legacyEnvPrefix` (`DSH_`), plus `readBrandEnv()` for current-first selection with legacy fallback.
- `homeDirName` (`.crypto-harness`) and `legacyHomeDirName` (`.dsh`), and `workspacePluginDirName` (`.crypto-harness-created-plugins`) with its legacy read name.
- `palette` (`darkBackground`, `lightBackground`, `primaryBlue`, `lightBlueStart`, `lightBlueEnd`, `logoGrayLight`, `logoGrayDark`) and `assets` (`mark`, `wordmark`).

Do not change the `@deepseek-ai/*` package scope, `engines.dsh`, `dsh.bundle`, `dsh.profile`, or internal configuration keys. Those remain technical identifiers.

## Brand assets

The canonical logo source is `assets/crypto-logo-white.jpg`. The earlier pixel PNGs remain in `assets/` untouched but are no longer used for UI branding. `scripts/derive-brand-assets.py` verifies the JPG digest, crops the ring mark, and writes the derivatives under `assets/brand/`:

- `assets/brand/mark.png` for sidebar and compact placements.
- `assets/brand/favicon-32.png`, `favicon-48.png`, `icon-192.png`, `icon-512.png`, `icon-maskable-512.png`, and `apple-touch-icon.png` for web and Desktop icon slots.
- `assets/brand/` files use smooth LANCZOS scaling on the white logo background; there is no pixel wordmark asset.

## Shared Web UI changes already available to Desktop

Desktop builds that consume the shared Client and Web artifacts receive these changes without Desktop-specific copies:

- `packages/client/ui-brand-official` renders the `crypto-logo-white.jpg` ring logo in the sidebar and welcome hero and keeps an image-free decorative lattice on the blank home in every client build profile.
- `packages/client/ui-theme` maps the palette into light and dark semantic tokens.
- Client locale dictionaries across all eight languages use `Crypto Harness`, `crypto-harness`, `CRYPTO_HOME`, and `.crypto-harness-created-plugins`; existing legacy paths remain readable.
- `packages/client/ui-settings-*`, `ui-plugin-manager`, `ui-entry-customization`, and `ui-creation-recommendations` use the neutral account and brand copy shipped by the shared client.
- `apps/web/public` icons and manifest metadata are derived from `assets/brand/`; reuse those derivatives for Desktop window and installer icons instead of the upstream whale assets.

## Desktop-owned work still required

The Desktop team still owns these items; this phase did not edit them:

- Product metadata and Electron identity: `productName`, `appId`, executable and window titles, application menu labels, About dialog, crash-report and log product names, and company and author metadata in `apps/desktop`.
- Icons and presentation assets under `apps/desktop/resources`, tray or taskbar icons, installer artwork, and Desktop-specific locale strings that still name the upstream product.
- Installer, uninstaller, file associations, protocol handlers, Windows and macOS packaging identifiers, signing certificates, notarization, and release artifact names.
- Auto-updater feed URLs, channel names, update prompts, and update verification metadata.
- Desktop-specific copies of the Computer Use helper name (`DSH Computer Use.app` and `DSH Computer Use Dev.app`) and macOS cache paths until the shared helper code is renamed.
- `apps/desktop/package.json` still has the legacy description and is recorded as a baseline residual; update it when the Desktop metadata changes land.

## CLI compatibility

`crypto-harness` is the primary executable and `dsh` remains a compatibility alias that prints one deprecation notice to stderr. `CRYPTO_HOME` takes precedence over `DSH_HOME`; the default home is `~/.crypto-harness`, with a read fallback to an existing `~/.dsh` directory. `CRYPTO_TELEMETRY_DISABLED` and `CRYPTO_PERMISSION_MODE` take precedence over their `DSH_*` counterparts. Desktop launch commands should use `crypto-harness` and pass an explicit home when isolation is required.

## Caveats

- Do not invent a Crypto Harness repository URL; upstream provenance remains the licensed DeepSeek Harness repository and is allowed as attribution.
- Keep `LICENSE` and `THIRD_PARTY_NOTICES.md` unchanged and retain the upstream "built on DeepSeek Harness" attribution.
- Several runtime prompt strings and helper bundle names still use the upstream product name in code (`packages/core/system-prompt`, `packages/context/harness-dev-context`, the Creator persona, and Computer Use app names). Their READMEs quote current behavior and remain baseline residuals until a code-and-snapshot pass changes them.
- The Python SDK runtime wheel still installs a `dsh` console command and requires `DSH_HOME`; `docs/user/guide/python-sdk.md` remains accurate to that runtime and is a separate follow-up.
