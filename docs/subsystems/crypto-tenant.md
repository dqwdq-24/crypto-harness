# Crypto tenant isolation

English | [中文](crypto-tenant.zh.md)

Crypto tenant isolation keeps authenticated browser users inside one Harness process from reading or changing one another's Sessions, Workspaces, files, attachments, terminals, or platform credentials through Remote APIs. It combines a durable ownership registry, per-user workspace roots, and a deny-by-default Remote access policy. It is an application-level control inside one shared Host process; it is not an operating-system sandbox for agent tools.

## Table of Contents

- [Principal and identity](#principal-and-identity)
- [Ownership registry](#ownership-registry)
- [Remote access allowlist](#remote-access-allowlist)
- [Workspace roots and path containment](#workspace-roots-and-path-containment)
- [Session and Workspace ownership](#session-and-workspace-ownership)
- [Per-user model credentials](#per-user-model-credentials)
- [Owner and local mode compatibility](#owner-and-local-mode-compatibility)
- [Known limitations](#known-limitations)
- [Deployment guidance](#deployment-guidance)
- [Dev Note](#dev-note)

-----

<a id="principal-and-identity"></a>
## Principal and identity

Crypto Auth admits each authenticated mock or external browser session with a `crypto-user` principal: `{ kind: 'crypto-user', userId, subject, displayName? }`. The `subject` is the stable, provider-scoped identity returned by the mounted adapter; `displayName` is attribution only and grants no authority. No identity provider, claim mapping, or production external endpoint is implemented by this subsystem.

`userId` is the lowercase SHA-256 hex digest of the UTF-8 subject. It is stable across restarts and browser sessions for the same configured provider, is safe as one path segment on supported platforms, and does not reveal the subject in filesystem paths. The principal keeps the original subject for attribution. `cryptoUserOf(ctx.invocation)` returns this principal only for a Crypto user; the owner, other principal kinds, and trusted in-process callers return `undefined`.

The local launch-token composition does not create a `crypto-user` principal. It keeps the existing `owner` Peer and bypasses tenant policy and root checks.

-----

<a id="ownership-registry"></a>
## Ownership registry

`@deepseek-ai/dsh-crypto-tenant` opens the `crypto_tenant` storage domain through `ctx.storageDomain`. Version 1 has two tables, `sessions` and `workspaces`, each mapping a Session or Workspace id to `{ userId, createdAt }`. Startup validates every record; an invalid record fails the domain instead of being treated as ownership.

The service exposes synchronous reads (`sessionOwner`, `workspaceOwner`, `ownsSession`, `ownsWorkspace`, `sessionIds`, `workspaceIds`) and serialized durable mutations (`assignSessionOwner`, `assignWorkspaceOwner`, `removeSessionOwner`, `removeWorkspaceOwner`). Reassignment to the same user is idempotent; assignment to a different user fails with `CRYPTO_TENANT_OWNER_CONFLICT`. Ownership changes invalidate affected Remote access snapshots.

A missing record means unowned. Unowned legacy or owner-created Sessions and Workspaces remain visible to the owner and are never visible to a Crypto user. Deleting a Workspace registration removes its ownership record. Normal `session/disposed` is unload rather than deletion and therefore retains the Session record; a future Session deletion path must remove it with the history.

-----

<a id="remote-access-allowlist"></a>
## Remote access allowlist

The Gateway asks `ctx.remoteAccess.decide()` before every Remote call, and list, search, control, and follow methods filter rows through `remoteAccess.allows()`. The `crypto-user` policy recomputes bindings from the in-memory ownership tables, so ownership changes take effect on the next decision and push a fresh access snapshot to open pages.

The global role permits only bootstrap reads and entry points: `commands/list`, `cryptoAuth/status`, `cryptoAuth/refresh`, `directoryPicker/list`, `directoryPicker/createDirectory`, `llm/listConfigurableProviders`, `llm/listProviders`, `models/catalog`, `productAnalytics/enabled`, `productAnalytics/report`, `productAnalytics/watchPolicy`, `session/list`, `session/search`, `session/control`, `session/create`, `workspace/follow`, `workspace/create`, and `workspace/initializeDefault`. The directory-picker and creation entries reach handlers only because those handlers enforce the caller's tenant root.

The Session role binds only Sessions owned by that user. It permits list, history, events, pages, projections, observation, state, wait, control, prompt, cancel, rename, model selection, queue updates, fork, attachment reads, exports, goals, jobs, file references, upload, skill catalog, question answers, subagent controls, reading-status marks, tool-result observation, terminal operations, file reads/list/search/watch, Workspace membership operations, and Session notifications. File operations are still subject to tenant path containment below.

The Workspace role binds only Workspaces owned by that user and permits follow, rename, delete, workspace and Session reordering, archiving all Sessions, and creating a Session in that Workspace. Every unknown endpoint is denied. Settings, plugin management/inventory, MCP, connector accounts, account and DeepSeek import, configuration editing, credential reads and writes, model-provider settings, native host picker, telemetry keys, and Liveshare owner controls have no binding.

Raw Fetch routes bypass Gateway dispatch, so they cannot inherit this decision automatically. The file-upload route asks the policy for `fileUploads/upload` on the named owned Session, and the Session ZIP/Markdown download routes ask for `session/export` on the named owned Session. Exact routes without an authorization hook remain owner-only.

-----

<a id="workspace-roots-and-path-containment"></a>
## Workspace roots and path containment

`workspaceRoot(userId)` returns the absolute path `<tenantsRoot>/<userId>/workspace`. `tenantsRoot` is a validated absolute Cordis Config value whose default is `dshHomePath('tenants')`; changing it relocates new roots and changes the path checked for existing users. `ensureWorkspaceRoot()` creates the tenant directory and workspace without following symlinks at either level and verifies their canonical containment.

Every user path check resolves both the declared path and the nearest existing ancestor through `realpath` before comparing them with the canonical workspace root. Absolute paths outside the root, `..` traversal, NUL input, and symlinks that leave the root are refused. Relative input is refused where an absolute host path is required.

Workspace adoption and Session creation use the same containment check. For a Crypto user, `workspace/initializeDefault` creates or reuses that user's own root even when other users already have Workspaces; `workspace.create` and `session.create` reject paths outside the caller's root. The owner's first-use Documents behavior is unchanged.

For a Crypto user, directory-picker listing and creation run only below that user's workspace root. Listings replace the host home and ancestor crumbs with the tenant root, and entries whose symlinks resolve outside the root are omitted. The native chooser cannot confine its UI to the root, so `directoryPicker/pick` is denied by policy and the controller refuses direct Crypto-user calls.

`workspaceFiles` checks the owning Session, the Session workspace root, and the user's tenant root after filesystem resolution. `read`, `readBytes`, `stat`, `list`, `search`, and `changes` reject resolved paths outside either boundary, including intermediate symlink escapes. The owner keeps the existing unrestricted read behavior.

`session/attachment` authorizes the named owned Session and, for a Crypto user, also requires the requested image or file reference to occur in a `user/message` content block of that Session's log. Passing another user's session id is denied by policy; copying another user's attachment id into the caller's own session request is rejected as `session/attachment-invalid`. Raw file upload authorizes the target Session before storage and stages the receipt under the resolved Agent for that Session.

Terminal Controller endpoints resolve their Agent or Session receiver through the `session` resource. The policy admits them only for an owned Session. Like every terminal operation, their process retains the shared OS-user permissions described under limits.

-----

<a id="session-and-workspace-ownership"></a>
## Session and Workspace ownership

The Session Controller passes the authenticated `crypto-user` id from the Remote invocation into `session.create`. The command selects the caller's tenant root as the default working directory, rejects an explicit `cwd` or Workspace outside it, rejects a foreign or unowned named Session through Gateway resources, and assigns the returned Session to that user. Reusing a blank Session is idempotent only for the same owner.

`session.fork` is admitted only on an owned source Session. After the child is created, the controller assigns the same owner to the child id. Side conversations and rewind children record `parentSession`; the tenant service listens to serial `agent/created` and copies the parent's owner to every derived Session before Agent publication completes. Subagent children use the same parent inheritance. A top-level Session created outside a Remote call has no authenticated user and remains unowned.

The Workspace Controller assigns ownership when a Crypto user creates or reuses a Workspace under the tenant root. Workspace rename, delete, ordering, archive, pin, and Session-placement endpoints require the owned Workspace or owned Session resource; reorder requests include their anchor ids as resources so a foreign anchor cannot be used. Responses that carry global Workspace or Session sets filter those sets to caller-visible ids before returning.

Workspace `follow` emits only owned Workspaces and their owned Session ids. Session `list`, `search`, and `control` filter through the same policy. Cold sessions are covered because the durable owner table is independent of whether an Agent or Session body is live.

-----

<a id="per-user-model-credentials"></a>
## Per-user model credentials

Crypto Auth derives a browser session's user id from its stored identity subject. `CryptoAuthRequest` and `connection()` accept an optional `userId`; when supplied, selection considers only active browser sessions whose derived user id matches. A supplied browser `sessionId` plus a different `userId` fails with `CRYPTO_AUTH_SESSION_INVALID`; no matching user session fails as signed out. Omitting both preserves the existing single-subject selection and ambiguity failure.

`@deepseek-ai/dsh-llm-crypto-platform` maps a model request's Session id through `cryptoTenants.sessionOwner()` and passes that `userId` into credential selection. In interactive mode a missing Session owner fails with `ACCOUNT_SIGN_IN_REQUIRED` instead of selecting any signed-in user's key. Each model request resolves its gateway base URL and headers from that user's credential; the DeepSeek transport uses the request-scoped base URL rather than one process-global signed-in credential.

Credential refresh markers, 401 rejection, revoked signals, and logout remain keyed by the browser session id. Refreshing or signing out one user does not alter another user's credential or abort another user's model request. Public status and errors still omit API keys, cookies, claims, and signing material.

-----

<a id="owner-and-local-mode-compatibility"></a>
## Owner and local mode compatibility

The default Web profile uses launch-token authentication in `local` mode. `crypto-auth` does not create a credential store, interactive route, or Crypto user Peer in that mode, so the launch-token browser and API remain owner Peers. The tenant service may be mounted for composition parity, but owner decisions bypass it and unowned legacy data remains visible.

Owner Peers also retain unrestricted Workspace and file behavior, arbitrary first-use directory selection, global settings and plugin management, and the existing single-user model-provider paths. The owner remains the only role that can inspect data created before tenant ownership existed.

-----

<a id="known-limitations"></a>
## Known limitations

- **Shared OS user and process.** All users' agents, tools, terminals, and subprocesses run as the harness operating-system user. Agent tools can read paths outside their tenant root and can read the shared `credentials-local` file if they know or discover its path. Tenant checks constrain browser-facing Remote operations; they do not constrain model-issued filesystem or shell access.
- **Shared credential file.** Crypto Auth selects only the owning user's platform credential for model authorization, but the Host stores all signed-in records in one credential provider file owned by the harness OS user. A hostile agent with OS-user filesystem access can read other records. Hard secret isolation requires separate OS users or instances and per-user credential storage.
- **No OS-level execution isolation.** Per-user roots are not mounts, chroots, sandboxes, or containers. Bash, filesystem tools, plugins, LSPs, MCP servers, and user terminals retain their normal shared-host access. Per-user container or Host deployment is required to prevent one user's workload from inspecting another user's processes, temporary files, credentials, or kernel-visible resources.
- **Single-process ownership.** The storage domain and change invalidation are in-process. Multiple writable Harness processes sharing one tenants root are unsupported and need a transactional shared ownership store with cross-process invalidation.
- **No legacy adoption.** Unowned Sessions and Workspaces are intentionally hidden from Crypto users. There is no automatic migration from directories, titles, or prior browser identities, and no claim endpoint that could expose another user's history.
- **No Session deletion path.** Session disposal is not deletion, so ownership rows remain. Any future deletion operation must remove the row together with authoritative Session data.

-----

<a id="deployment-guidance"></a>
## Deployment guidance

Mount `@deepseek-ai/dsh-crypto-tenant` with an explicit absolute `tenantsRoot` on a volume writable by the Harness OS user. Keep it outside per-user workspace directories so a tenant cannot replace the registry root with a symlink. Use the browse directory picker for remote deployments; the native chooser remains an owner-only capability.

Configure mock or external Crypto Auth, a stable provider subject for every user, TLS, trusted hosts or origins, and Secure cookies at the proxy edge. Do not expose owner-only settings, plugin, MCP, connector, credential, or account routes to untrusted users; the policy denies them, and client surfaces should show the denial instead of enabling those controls.

For strong multi-tenant security, deploy one Harness process and OS user per tenant, or put each tenant in its own container with a separate writable volume and credential store. A reverse proxy may route users to instances but must authenticate or otherwise bind each request to the correct instance. Shared-host P0 deployment is suitable only when users are trusted not to instruct agents to attack the shared OS account.

<a id="dev-note"></a>
## Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

None.

</details>

<!-- BEGIN GENERATED cordis-surface (gen-cordis-catalog.ts) — do not edit between markers -->

<a id="cordis-surface"></a>

## Cordis API

Generated from source by `scripts/gen-cordis-catalog.ts` (verified fresh by `pnpm run verify-cordis-catalog` in doc-sync; regenerate with `pnpm run gen-cordis-catalog`) — the language sides differ only in locale-specific paired document paths. Signature blocks use a `ts cordis-catalog` fence and keep the original source JSDoc; dispatch modes are defined in the [primer](../cordis-primer.md#dispatch-modes), and the framework-inherited `ctx` API lives in [cordis-api/inherited.md](../cordis-api/inherited.md).

<a id="ctxcryptotenants--cryptotenants"></a>

### `ctx.cryptoTenants` — `CryptoTenants`

Durable owner registry, safe per-user workspace roots, and the `crypto-user` Remote policy. Lists and snapshots read ownership synchronously from the opened storage domain; assignments serialize so two callers cannot replace an existing owner.

```ts cordis-catalog
/**
 * Return the workspace root path for one user without creating it.
 * @param userId - validated derived user id.
 * @returns the absolute `<tenantsRoot>/<userId>/workspace` path.
 */
workspaceRoot(userId: string): string

/**
 * Create and canonicalize one user's tenant and workspace directories.
 * Existing symlinks and non-directory entries at either level are refused.
 * @param userId - validated derived user id.
 * @returns the canonical workspace root.
 */
async ensureWorkspaceRoot(userId: string): Promise<string>

/**
 * Resolve one host path and require it to stay inside the user's workspace root.
 * Existing symlinks are followed before containment; a missing path resolves
 * through its nearest existing ancestor so symlinked parents cannot escape.
 * @param userId - validated derived user id.
 * @param path - fully qualified candidate path.
 * @param mustExist - whether every path component must already exist.
 * @returns the canonical contained path.
 * @throws {CryptoTenantError} when the path is relative, escapes, or a symlinked tenant directory is used.
 */
async containPath(userId: string, path: string, mustExist: boolean = true): Promise<string>

/**
 * Test an already canonical path against the user's canonical workspace root.
 * @param userId - validated derived user id.
 * @param path - canonical path from a filesystem provider.
 * @returns whether the path is the workspace root or one of its descendants.
 */
containsCanonicalPath(userId: string, path: string): boolean

/**
 * Follow an existing path and test whether it remains inside the user's workspace root.
 * @param userId - validated derived user id.
 * @param path - existing path whose symlinks should be resolved.
 * @returns true only when the canonical target is contained.
 */
async containsExistingPath(userId: string, path: string): Promise<boolean>

/**
 * Read the owner of one Session.
 * @param sessionId - Session identity.
 * @returns the owning user id, or `undefined` for an unowned legacy or owner-created Session.
 */
sessionOwner(sessionId: SessionId): string | undefined

/**
 * Read the owner of one Workspace registration.
 * @param workspaceId - Workspace identity.
 * @returns the owning user id, or `undefined` for an unowned Workspace.
 */
workspaceOwner(workspaceId: WorkspaceId): string | undefined

/**
 * Test whether one user owns a Session.
 * @param sessionId - Session identity.
 * @param userId - candidate user id.
 * @returns whether the durable owner is that user.
 */
ownsSession(sessionId: SessionId, userId: string): boolean

/**
 * Test whether one user owns a Workspace.
 * @param workspaceId - Workspace identity.
 * @param userId - candidate user id.
 * @returns whether the durable owner is that user.
 */
ownsWorkspace(workspaceId: WorkspaceId, userId: string): boolean

/**
 * List the Session identities owned by one user.
 * @param userId - validated user id.
 * @returns owned Session ids in registry order.
 */
sessionIds(userId: string): readonly SessionId[]

/**
 * List the Workspace identities owned by one user.
 * @param userId - validated user id.
 * @returns owned Workspace ids in registry order.
 */
workspaceIds(userId: string): readonly WorkspaceId[]

/**
 * Durably assign a Session to one user. Reassigning to the same user is idempotent.
 * @param sessionId - Session identity.
 * @param userId - owning user id.
 * @throws {CryptoTenantError} code `CRYPTO_TENANT_OWNER_CONFLICT` when another user already owns it.
 */
assignSessionOwner(sessionId: SessionId, userId: string): Promise<void>

/**
 * Durably assign a Workspace to one user. Reassigning to the same user is idempotent.
 * @param workspaceId - Workspace identity.
 * @param userId - owning user id.
 * @throws {CryptoTenantError} code `CRYPTO_TENANT_OWNER_CONFLICT` when another user already owns it.
 */
assignWorkspaceOwner(workspaceId: WorkspaceId, userId: string): Promise<void>

/**
 * Remove a Session ownership record after authoritative Session deletion.
 * @param sessionId - deleted Session identity.
 * @param userId - optional expected owner; an unexpected owner is left intact.
 * @returns whether an ownership record was removed.
 */
removeSessionOwner(sessionId: SessionId, userId?: string): Promise<boolean>

/**
 * Remove a Workspace ownership record after authoritative registration deletion.
 * @param workspaceId - deleted Workspace identity.
 * @param userId - optional expected owner; an unexpected owner is left intact.
 * @returns whether an ownership record was removed.
 */
removeWorkspaceOwner(workspaceId: WorkspaceId, userId?: string): Promise<boolean>
```

Types: [SessionId](core.md) · [WorkspaceId](workspace.md)

Source: [`packages/auth/crypto-tenant/src/index.ts`](../../packages/auth/crypto-tenant/src/index.ts)
<!-- END GENERATED cordis-surface -->
