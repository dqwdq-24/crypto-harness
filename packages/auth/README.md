---
description: "The Crypto authentication package group: sign-in adapters, browser sessions, tenant ownership and access policy, API-platform credentials, and external integration checks."
kind: "package-group"
---

# auth/ — Crypto authentication and platform credentials

English | [中文](README.zh.md)

## Summary

This group connects a Web browser to the identity provider and API management platform selected by a deployment. `crypto-auth` owns signed browser sessions, Host-only platform credentials, model authorization, the mock adapter, and the external adapter contract. `crypto-tenant` owns multi-user Session and Workspace ownership, tenant workspace roots, and the access policy for authenticated browser users. The real identity and API-management protocol remains a separately mounted implementation.

## Table of Contents

- [Packages](#packages)
- [Related documentation](#related-documentation)
- [Dev Note](#dev-note)

-----

<a id="packages"></a>
## Packages

| Package | Role |
|---|---|
| [`crypto-auth/`](crypto-auth/README.md) | Browser sign-in sessions, secure cookies, credential storage, model-request authorization, and adapters |
| [`crypto-tenant/`](crypto-tenant/README.md) | Per-user ownership, workspace-root containment, and the Remote access policy for Crypto browser users |

<a id="related-documentation"></a>
## Related documentation

- [Crypto authentication subsystem](../../docs/subsystems/crypto-auth.md) — architecture, adapter contract, security rules, and external integration checklist.
- [Crypto tenant subsystem](../../docs/subsystems/crypto-tenant.md) — principal model, ownership storage, path containment, and deployment limits.
- [Credential storage](../credentials/README.md) — the Host records used for signing keys, sessions, provider claims, and model API keys.
- [Crypto Platform model provider](../llm/llm-crypto-platform/README.md) — the model route that consumes authorized headers.

<a id="dev-note"></a>
## Dev Note

None.
