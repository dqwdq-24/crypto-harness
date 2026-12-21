---
description: "Provider-neutral browser authentication and API-management credentials for Crypto Harness: local, deterministic mock, and validated external adapter modes with Host-only model authorization."
kind: "package-reference"
---

# @deepseek-ai/dsh-crypto-auth

English | [中文](README.zh.md)

## Summary

`dsh-crypto-auth` signs users in through an API management platform and supplies their model gateway credential to Host requests. It owns secure browser sessions, state and CSRF checks, quota-aware refresh, 401 invalidation, and logout cancellation. Use `local` to preserve launch-token access, `mock` to exercise the complete flow, or mount an external adapter for a real identity protocol. The browser sees only non-secret identity, gateway, expiry, and quota state.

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

Mount the Host plugin in a Web composition. Local mode is the default and registers no interactive Crypto surface.

### When to choose it

Choose `local` for existing launch-token access. Choose `mock` only for development and tests that must exercise the real start, callback, cookie, peer, credential, refresh, and logout path. Choose `external` only with an independently mounted `CryptoAuthAdapter`; absent configuration or adapter fails at load.

### Minimal configuration

```yaml
- id: crypto-auth
  name: '@deepseek-ai/dsh-crypto-auth'
  config:
    mode: mock
```

The generated [configuration catalog](../../../docs/config-catalog.md#deepseek-aidsh-crypto-auth) owns every field, default, and bound. The [subsystem contract](../../../docs/subsystems/crypto-auth.md) owns the external adapter interface, cookie semantics, credential lifecycle, and integration checklist.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The service registers a synchronous cookie verifier with `ctx.connection.authentication` and, in mock or external mode, creates one `crypto-user` Peer per admitted browser session. Local mode keeps the launch-token owner Peer. Public sign-in and callback routes remain anonymous only until the core validates state and a signed CSRF cookie; successful callbacks issue a separate signed session cookie. The `cryptoAuth` Remote namespace exposes status and explicit refresh only to that admitted Peer.

Session and signing-key records use `ctx.credentials`. The model key and opaque adapter claims remain Host-only; model consumers receive headers, metadata, an abort signal, and a rejection operation. A model request with a tenant `userId` can select only that user's active browser sessions. Refresh is coalesced per session and checks quota before releasing headers.

### Source map

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Session admission, sign-in completion, credential authorization, refresh, and logout |
| [`src/session-store.ts`](src/session-store.ts) | Signed cookie, pending state, credential-backed session journal, expiry, and revocation |
| [`src/adapters.ts`](src/adapters.ts) | Deterministic mock provider and fail-loud external stub |
| [`src/http.ts`](src/http.ts) | Anonymous browser routes, JSON/HTML failures, and brand-asset delivery |
| [`src/types.ts`](src/types.ts) | Adapter, identity, quota, status, and authorization types |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Crypto authentication subsystem](../../../docs/subsystems/crypto-auth.md) — complete runtime contract and external integration checklist.
- [Credential store](../../credentials/credentials/README.md) — grant records and serialized read-modify-write.
- [Crypto Platform model provider](../../llm/llm-crypto-platform/README.md) — the shipped model consumer.
- [Web authentication client](../../client/ui-crypto-auth/README.md) — localized account and credential controls.

-----

<a id="model-experience"></a>
## Model Experience

None, as this package contributes no prompt, tool, or message content. It supplies model providers with request headers and structured failures that those providers place in their own model-visible results.

#### KV Cache effect

No invalidation; credentials and quota metadata never enter a request prefix.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- **External protocol is integration work** — no production identity or API-management endpoint is built in.
- **One provider subject per unbound model request** — different active subjects fail as ambiguous instead of selecting another user's credential.
- **Process-local pending sign-in** — start and callback need sticky routing in a multi-instance deployment.
- **No background revocation poll** — provider revocation is observed at verification, refresh, or a 401 rejection path.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
