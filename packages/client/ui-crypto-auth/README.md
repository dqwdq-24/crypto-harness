---
description: "Web account summary, credential readiness, quota, refresh, and sign-out controls for Crypto authentication in mock and external modes, hidden in local launch-token mode."
kind: "package-reference"
---

# @deepseek-ai/dsh-client-ui-crypto-auth

English | [中文](README.zh.md)

## Summary

`dsh-client-ui-crypto-auth` shows the signed-in API-platform user and the non-secret model gateway, expiry, readiness, and quota state. It provides explicit credential refresh and sign-out from the sidebar footer. Local mode renders nothing, preserving launch-token Web behavior. The browser never receives or renders the model API key, provider claims, or session cookie.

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

The Web bundle mounts this package without configuration. The Host's `crypto-auth` row injects the active mode; the client registers controls only for `mock` and `external`.

### When to choose it

Use it with an interactive `crypto-auth` deployment. Local launch-token deployments leave it inert, and compositions without the Crypto authentication Host service must omit the row.

### Minimal configuration

```yaml
- id: ui-crypto-auth
  name: '@deepseek-ai/dsh-client-ui-crypto-auth'
```

The package has no Local Config fields. Authentication mode and public route paths arrive through the non-secret `CRYPTO_HARNESS_AUTH_CONFIG` index injection owned by [`dsh-crypto-auth`](../../auth/crypto-auth/README.md).

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The plugin reads authenticated status and performs explicit refresh through the generated `ctx.remote.cryptoAuth` namespace. Signing out uses the public same-origin logout route so the Host can clear the `HttpOnly` cookie; the client never reads that cookie. State is an injected snapshot store, and the account dialog uses shared Button and Modal primitives rather than owning global state.

All visible text, status labels, actions, and failures use the typed eight-locale dictionary. The dialog presents the gateway URL as text, a browser-localized expiry, and quota metadata, with long values wrapping inside the narrow layout.

### Source map

| File | Role |
|---|---|
| [`src/client/index.ts`](src/client/index.ts) | Remote status/refresh, logout fetch, snapshot state, slot registration, and local-mode guard |
| [`src/client/CryptoAccount.tsx`](src/client/CryptoAccount.tsx) | Sidebar trigger, summary dialog, disabled/busy states, and visible failures |
| [`src/client/locales.ts`](src/client/locales.ts) | Typed English, Chinese, Japanese, Spanish, French, German, Russian, and Portuguese copy |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Crypto authentication subsystem](../../../docs/subsystems/crypto-auth.md) — cookie, credential, and model-authorization behavior.
- [Crypto authentication Host package](../../auth/crypto-auth/README.md) — the status and refresh Remote owner.
- [Sidebar slots](../../client/ui-sidebar/README.md) — the footer-action location used by the trigger.

-----

<a id="model-experience"></a>
## Model Experience

None, as this package renders Host status only and sends nothing to a model.

#### KV Cache effect

No invalidation; no UI state enters a model request.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- **Web only** — Desktop keeps its own presentation and does not mount this package.
- **Summary rather than full account management** — registration, purchase, and API-key management stay on the external API management platform.
- **No secret reveal** — the dialog intentionally cannot show, copy, or edit the model API key.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
