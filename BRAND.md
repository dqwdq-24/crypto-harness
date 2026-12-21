# Crypto Harness brand decision record

Status: current (updated after PLAN.md clarifications). This record governs the user-visible rebrand described in [PLAN.md](PLAN.md).

## Identity and positioning

| Item | Decision |
| --- | --- |
| Display name | **Crypto Harness** (all locales; no separate Chinese product name) |
| Short name | **Crypto** in prose and interfaces; **CH** where space is constrained |
| Positioning | **cryptanalysis (密码分析) agent harness** |
| Meaning | **Crypto** refers to the team's cryptanalysis results and capabilities, not cryptocurrency, trading, or a general cryptography course |
| Logo mark | [`assets/crypto-logo-white.jpg`](assets/crypto-logo-white.jpg) — square silver interwoven ring logo used in the sidebar, welcome hero, login page, website, and as the source for derived icons |
| Legacy assets | `assets/crypto-logo.png` and `assets/crypto-harness.png` remain in `assets/` but are no longer used for UI branding; the home page carries no pixel wordmark image |

Crypto Harness carries cryptanalysis capabilities through an agent harness. Brand copy must preserve that distinction and must not imply cryptocurrency or trading functionality.

## User-facing interfaces

- **CLI:** primary command is `crypto-harness`. Keep `dsh` as a compatibility alias; invoking it prints a deprecation notice and continues to work.
- **Environment:** new user-visible configuration uses `CRYPTO_`. Existing `DSH_*` variables remain readable for compatibility.
- **Home directory:** default is `~/.crypto-harness`. Existing `~/.dsh` data is supported through a read fallback during migration; when both exist, the new location takes precedence.
- **Internal package names:** `@deepseek-ai/*` package scopes remain unchanged in this rebrand (Phase F deferred). They are implementation identifiers; any that surface in UI/help/errors must be replaced with neutral copy.
- **Target platform:** Web, deployed on a cloud server and accessed through a browser. Desktop packaging/signing/updating is owned by other teammates; shared brand constants and assets must be reusable by Desktop.

## Visual identity

Palette derived from the pixel brand assets:

| Role | Value | Use |
| --- | --- | --- |
| Dark background | `#181A1C` | Primary dark canvas / wordmark background |
| Light background | `#F6F8FC` | Neutral light canvas in the brand's cool blue-gray family |
| Primary blue | `#7EA0DD` | Primary accent |
| Light blue | `#91B2E8` → `#D3E1FD` | Gradient highlights |
| Logo gray | `#B9B9B9` / `#757575` | Grayscale pixel mark on dark/light surfaces |

Logo/icon derivatives (Web favicon, PWA icons, mark) are generated from `assets/crypto-logo-white.jpg` by `scripts/derive-brand-assets.py` and published to Web and website assets. Pixel imagery is not used in the UI.

## Capabilities and architecture

- **Cryptanalysis capabilities:** team-authored cryptanalysis skills plus tool integrations, plugged in as Cordis plugin packages under `packages/cryptanalysis/` (Phase 6). Skill content and tool list will be supplied by the team.
- **System modules:** harness (this repository) + API management platform + chat. Users register on the API management platform, purchase quota, then sign in to harness which automatically reads their model API credentials (base URL, API key, quota status).
- **Model provider:** follows the existing DeepSeek provider architecture (multi-provider configuration, credentials store, request authentication ordered by billing source, 401 invalidation, logout abort). Default gateway/provider is configuration-driven; the DeepSeek provider remains optional.

## Authentication

Authentication exposes three configured modes: `local`, `mock`, and `external`. External identity-provider and API-management interfaces are **TBD** and owned by the user; nothing concrete shall be hardcoded in this rebrand. Phase 7 defines the provider-neutral adapter interface (sign-in and platform API credential retrieval), configuration contract, Mock Provider, Web login UI, tests, and integration guide.

## Plan references

- Phase 0 defines this decision record and the repository baseline (PLAN.md section 1).
- Phase 1 creates the shared brand constants and audit guard (section 2).
- Phases 2–3 implement CLI and Web surfaces; Phase 4 coordinates shared assets with Desktop owners; Phase 5 updates documentation and website (sections 3–6).
- Phase 6 adds cryptanalysis plugin packages (section 7).
- Phase 7 implements the authentication/platform credential seam and integration guide (section 8).
- Phase F remains deferred; it is the only place where deep internal identifiers may change (section 9).
- Phase 8 validates the final Web build and produces the rebrand report (section 10).
