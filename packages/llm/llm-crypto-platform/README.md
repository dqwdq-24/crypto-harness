---
description: "The model provider route that uses the signed-in API-management platform credential for Crypto Harness model requests, with config-driven models and visible missing, quota, expiry, and 401 failures."
kind: "package-reference"
---

# @deepseek-ai/dsh-llm-crypto-platform

English | [中文](README.zh.md)

## Summary

`dsh-llm-crypto-platform` lets Crypto Harness send model requests with the gateway URL and API key obtained from the signed-in API management platform. The provider route, display name, model catalog, request limits, and retry policy come from configuration; credentials come only from `ctx.cryptoAuth`. Missing sign-in, exhausted quota, expiry, and a rejected key fail visibly without using another provider's credential.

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

Mount this provider with `crypto-auth` when the platform adapter is configured and the platform gateway serves the Messages-compatible protocol. It is disabled in the default Web profile.

### When to choose it

Choose it for model requests paid by the API management platform. Use the retained API-key or account providers for their own explicitly configured credentials. The default Web mock overlay enables this provider with one local mock model.

### Minimal configuration

```yaml
- id: llm-crypto-platform
  name: '@deepseek-ai/dsh-llm-crypto-platform'
  config:
    provider: crypto-platform
    displayName: Crypto Platform
    models:
      - id: platform-model
        name: Platform model
        inputModalities: [text]
```

The generated [configuration catalog](../../../docs/config-catalog.md#deepseek-aidsh-llm-crypto-platform) owns each transport field, default, and bound. The model list has no vendor default.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

The plugin reuses the existing Messages adapter transport but not its credential source. For each model request it reads the Session's owning `userId` from `ctx.cryptoTenants`, asks `cryptoAuth.connection(signal, userId)` for that user's gateway, and calls `cryptoAuth.authorize(...)` with the same user. The shared transport uses the request-scoped base URL. Authorization supplies a logout abort signal and a 401 rejection callback. The provider maps `CryptoAuthError` failures to `LlmError` and contains no fallback credentials.

### Source map

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Provider route, catalog configuration, credential bridge, error mapping, and model discovery |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

- [Crypto authentication subsystem](../../../docs/subsystems/crypto-auth.md) — session, adapter, quota, and 401 behavior.
- [Crypto tenant subsystem](../../../docs/subsystems/crypto-tenant.md) — Session ownership and per-user credential selection.
- [Crypto authentication package](../../auth/crypto-auth/README.md) — the Host authorization service.
- [Messages transport](../../llm/llm-deepseek/README.md) — the reused adapter and request settings.

-----

<a id="model-experience"></a>
## Model Experience

### Platform-authenticated model requests

#### What the model sees

Requests on each configured `provider` route carry the Conversation's messages through the Messages-compatible transport. This plugin adds no prompt text or tools. Missing sign-in, rejected credentials, and exhausted quota become request-error results with stable codes.

#### Token effect

Authentication and discovery add no input tokens. Configured model context and output limits become request metadata for later assembly.

#### KV Cache effect

No invalidation; credential rotation changes only request headers outside the cached prompt prefix.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

- **Messages-compatible gateway required** — the shipped transport uses `/v1/messages`; another protocol needs another LLM adapter using the same authorization service.
- **Session ownership required** — an interactive model request must name a Session owned by a Crypto user; an unowned Session fails with `ACCOUNT_SIGN_IN_REQUIRED`.
- **Disabled by default** — a deployment must select an interactive auth adapter, provide a model catalog, and enable the row explicitly.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
