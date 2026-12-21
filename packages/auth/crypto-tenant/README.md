---
description: "Durable per-user Session and Workspace ownership, contained tenant workspace roots, and the Remote access policy for authenticated Crypto Harness browser users."
kind: "package-reference"
---

# @deepseek-ai/dsh-crypto-tenant

English | [中文](README.zh.md)

## Summary

Use this package to keep multiple authenticated Crypto Harness users inside one Host without exposing each other's Sessions, Workspaces, attachments, or files through Remote APIs. It maps each browser user to a stable tenant id, stores Session and Workspace ownership durably, confines directory and file UI operations to that user's workspace root, and registers a deny-by-default access policy. Local launch-token mode continues to run as the single owner and bypasses tenant restrictions.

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

The Web bundle mounts this service for every profile. Interactive authentication needs no extra wiring: `@deepseek-ai/dsh-crypto-auth` admits each mock or external browser session as a `crypto-user` Peer, and this service supplies the policy and ownership records that the Gateway reads.

### When to choose it

Use this package for a multi-user Web deployment on one Harness instance. It provides in-process ownership and path checks, not an operating-system security boundary. A deployment that must protect users from agent tools or the harness OS user needs a separate per-user container or Host instance.

### Minimal configuration

```yaml
- name: '@deepseek-ai/dsh-crypto-tenant'
  config:
    tenantsRoot: /var/lib/crypto-harness/tenants
```

The generated [configuration catalog](../../../docs/config-catalog.md#deepseek-aidsh-crypto-tenant) is the authoritative field reference. When `tenantsRoot` is omitted, it resolves to `dshHomePath('tenants')` when the plugin loads.

### Ownership and access behavior

Crypto Auth derives `userId` as the lowercase SHA-256 hex digest of the configured provider's stable subject. The user principal retains the subject and optional display name for attribution. A Session created through `session/create` is assigned to its caller, an ordinary fork receives the source owner, and a derived Session with `parentSession` inherits the parent owner when its Agent is announced.

The service stores ownership in the `crypto_tenant` storage domain. Missing records mean unowned: legacy and owner-created Sessions and Workspaces remain visible to the owner but are invisible to every Crypto user. Invalid records fail domain startup instead of granting access. Workspace deletion removes its ownership record; a future Session deletion path must call `removeSessionOwner`.

The policy grants global bootstrap reads and creation entry points, read and write actions on each owned Session, and mutation actions on each owned Workspace. Owner-only settings, plugin management, credentials, account, MCP, connector, configuration, telemetry, and native directory-picker endpoints are absent and therefore denied. Unknown endpoints are denied by default.

Each user's workspace root is `<tenantsRoot>/<userId>/workspace`. Directory-picker listing and creation, Workspace adoption, Session creation, and Workspace file reads resolve real paths and reject traversal, escaping symlinks, and paths outside both the owned Session workspace and the user's tenant root. Raw file-upload and Session-export Fetch routes ask the same Remote access policy before reading or storing data.

-----

<a id="understand-the-implementation"></a>
## Understand the implementation

<details>
<summary>Implementation internals — click to expand</summary>

### Design concept

The user id is a deterministic hash of the adapter subject, so ownership records survive process restarts without storing provider credentials. A single serialized mutation chain prevents two owners from racing to claim one Session or Workspace. Read APIs use the in-memory domain tables synchronously, while every ownership change commits before it becomes visible.

The service reads ownership only from its domain. It does not infer access from paths, Workspace membership, or authenticated session presence. Derived Sessions inherit from their recorded parent because subagent and side-conversation creation does not pass through the top-level Session create endpoint.

### Source map

| File | Role |
|---|---|
| [`src/index.ts`](src/index.ts) | Cordis service, durable registry, path containment, and Agent-derived ownership |
| [`src/access-policy.ts`](src/access-policy.ts) | Deny-by-default roles and snapshot bindings for `crypto-user` |
| [`src/principal.ts`](src/principal.ts) | Derived user-id validation for durable records and path segments |
| [`src/config.ts`](src/config.ts) | Tenant-root default and absolute-path validation |
| [`src/spec.ts`](src/spec.ts) | `crypto_tenant` storage-domain version and ownership schema |

</details>

-----

<a id="further-exploration"></a>
## Further Exploration

Read these pages for the surrounding ownership and access seams:

- [Crypto authentication](../crypto-auth/README.md) — sign-in sessions, adapters, and per-user model credentials.
- [Crypto tenant subsystem](../../../docs/subsystems/crypto-tenant.md) — principal model, complete policy, containment rules, and deployment limitations.
- [Remote access](../../api/remote-access/README.md) — resource bindings, Gateway decisions, list filtering, and access snapshots.
- [Workspace registry](../../workspace/workspace/README.md) — durable Workspace identity and Session membership.

-----

<a id="model-experience"></a>
## Model Experience

### Tenant access control

#### What the model sees

Nothing. The package registers no `tool`, injects no prompt text, and appends no `session/event`. Ownership and path decisions stay on the Host; only an already admitted Session operation reaches the Agent runtime.

#### Token effect

Zero: no tenant identifier, ownership record, or access decision enters a model request.

#### KV Cache effect

Independent: access checks and ownership writes never alter request prefixes, so they cannot invalidate provider cache reuse.

## Known Limitations and Deferred Work

<a id="known-limitations-and-deferred-work"></a>

These limitations are part of the P0 security boundary and must remain visible in deployment documentation.

- **Shared OS user and process** — every tenant runs tools, subprocesses, and agents as the same harness operating-system user. Agent tools can still read files outside their tenant root and can read the shared Host credential file if they reach its path. Hard secret and execution isolation requires one container or Host instance per user with separate OS users and credential stores.
- **Application-level path checks** — Workspace files, directory picking, and create/fork entry points enforce tenant containment, but existing shell, terminal, filesystem tool, and plugin capabilities retain their normal OS-user access. Do not treat tenant roots as operating-system mounts or sandboxes.
- **Single-process registry** — the storage domain has no cross-process change feed or distributed mutation lock. Run one writable Host per tenant registry; horizontal scaling needs a shared transactional ownership store and sticky or shared auth state.
- **No legacy adoption UI** — unowned Sessions and Workspaces remain owner-only. A deployment with pre-existing user data needs an explicit operator migration that assigns ownership without guessing from paths or display names.
- **No Session deletion endpoint** — Session ownership records survive normal Agent disposal because disposal is not deletion. A Session-deletion implementation must remove the record in the same operation that removes the Session history.

<a id="dev-note"></a>
### Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>
