---
kind: upgrade-guide
description: "Crypto Auth mock and external browser users are now tenant-scoped instead of owner Peers."
---

# Crypto Auth browser users are now tenant-scoped

English | [中文](guide.zh.md)

## Change

In `mock` and `external` modes, each admitted browser session previously produced an `owner` Peer, giving every signed-in user full Host access. It now produces a `crypto-user` Peer with a stable user id derived from the adapter subject. The shipped `crypto-tenant` policy allows only bootstrap reads and operations on Sessions and Workspaces owned by that user. Settings, plugin management, credentials, account, MCP, connector, configuration, telemetry, custom Remote namespaces, and native directory-picker endpoints are denied unless explicitly added to the policy. Legacy Sessions and Workspaces without an ownership record are visible only to the owner.

The Web bundle now mounts `@deepseek-ai/dsh-crypto-tenant`. A Crypto user's first Workspace, default Session directory, Workspace adoption, directory-picker browsing, Workspace file operations, terminal operations, and raw file upload/export routes are confined to `<tenantsRoot>/<userId>/workspace` and to owned resources. Model requests select the owning Session user's signed-in credential. Local mode keeps launch-token owner Peers and the existing arbitrary-path behavior.

Affected: deployments using Crypto Auth in `mock` or `external` mode, custom browser plugins that call Remote endpoints outside the shipped allowlist, automation that relies on every signed-in user acting as owner, and installations that expect first-use Workspaces under the OS Documents directory for those users.

## Migration

1. For a single-user local deployment, keep `crypto-auth.config.mode: local`. No data migration is required; launch-token owners retain existing access.
2. For an interactive deployment, keep the shipped `crypto-tenant` row and set an explicit absolute `tenantsRoot` on a writable volume. Back up the Harness home before the first start. Existing unowned Sessions and Workspaces remain owner-only; either export and recreate needed data for each user or assign ownership through `ctx.cryptoTenants` before exposing the deployment.
3. Review custom browser plugins and scripts. Replace owner-only endpoints with supported Session- or Workspace-scoped operations, or keep that integration in the owner/local profile. A custom Remote namespace stays denied to `crypto-user` until this package's allowlist and tests explicitly cover it.
4. Start the profile, sign in as two users, and confirm that each `session/list` and `workspace/follow` contains only that user's resources, foreign mutation calls return `remote-access/denied`, and each model request uses its Session owner's credential.
