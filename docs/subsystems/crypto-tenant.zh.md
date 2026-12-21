# Crypto 租户隔离

[English](crypto-tenant.md) | 中文

Crypto 租户隔离防止同一个 Harness 进程中已认证的浏览器用户通过 Remote API 读取或修改彼此的 Session、Workspace、文件、附件、终端或平台凭据。它组合持久归属注册表、按用户划分的工作区根目录以及默认拒绝的 Remote 访问策略。它属于共享 Host 进程内的应用级控制，不是 agent 工具的操作系统沙箱。

## 目录

- [Principal 与身份](#principal-and-identity)
- [归属注册表](#ownership-registry)
- [Remote 访问允许列表](#remote-access-allowlist)
- [工作区根目录与路径限制](#workspace-roots-and-path-containment)
- [Session 与 Workspace 归属](#session-and-workspace-ownership)
- [按用户选择模型凭据](#per-user-model-credentials)
- [Owner 与 local 模式兼容](#owner-and-local-mode-compatibility)
- [已知限制](#known-limitations)
- [部署指南](#deployment-guidance)
- [开发备注](#dev-note)

-----

<a id="principal-and-identity"></a>
## Principal 与身份

Crypto Auth 会把每个已认证的 mock 或 external 浏览器会话接纳为 `crypto-user` principal：`{ kind: 'crypto-user', userId, subject, displayName? }`。`subject` 是所挂载适配器返回的稳定且限定于 Provider 的身份；`displayName` 仅用于归属展示，不授予权限。该子系统不实现身份提供方、claim 映射或生产外部端点。

`userId` 是 UTF-8 subject 的小写 SHA-256 十六进制摘要。对于同一配置 Provider，它在进程重启和浏览器会话之间保持稳定，可作为受支持平台上的单一安全路径段，并且不会在文件系统路径中暴露 subject。principal 仍保留原始 subject 用于归属。`cryptoUserOf(ctx.invocation)` 仅为 Crypto 用户返回该 principal；owner、其他 principal 类型和受信任进程内调用返回 `undefined`。

Local 启动令牌组合不会创建 `crypto-user` principal，而是保留现有 `owner` Peer 并绕过租户策略与根目录检查。

-----

<a id="ownership-registry"></a>
## 归属注册表

`@deepseek-ai/dsh-crypto-tenant` 通过 `ctx.storageDomain` 打开 `crypto_tenant` 存储域。版本 1 包含 `sessions` 和 `workspaces` 两张表，分别把 Session 或 Workspace 标识映射为 `{ userId, createdAt }`。启动时会校验每条记录；损坏记录会使域启动失败，而不会被当作归属。

服务提供同步读取（`sessionOwner`、`workspaceOwner`、`ownsSession`、`ownsWorkspace`、`sessionIds`、`workspaceIds`）和串行持久变更（`assignSessionOwner`、`assignWorkspaceOwner`、`removeSessionOwner`、`removeWorkspaceOwner`）。分配给同一用户是幂等的；分配给不同用户会以 `CRYPTO_TENANT_OWNER_CONFLICT` 失败。归属变更会使相关 Remote 访问快照失效。

缺少记录表示无归属。旧版或由 owner 创建的 Session 与 Workspace 对 owner 可见，但对任何 Crypto 用户都不可见。删除 Workspace 注册记录时会移除其归属记录。正常的 `session/disposed` 是卸载而非删除，因此会保留 Session 记录；以后实现 Session 删除路径时必须随历史记录一起移除。

-----

<a id="remote-access-allowlist"></a>
## Remote 访问允许列表

Gateway 在每次 Remote 调用前询问 `ctx.remoteAccess.decide()`，列表、搜索、控制和 follow 方法通过 `remoteAccess.allows()` 过滤行。`crypto-user` 策略每次根据内存归属表重新计算绑定，因此归属变更会在下一次决策立即生效，并向打开页面推送新访问快照。

全局角色只允许启动读取与入口：`commands/list`、`cryptoAuth/status`、`cryptoAuth/refresh`、`directoryPicker/list`、`directoryPicker/createDirectory`、`llm/listConfigurableProviders`、`llm/listProviders`、`models/catalog`、`productAnalytics/enabled`、`productAnalytics/report`、`productAnalytics/watchPolicy`、`session/list`、`session/search`、`session/control`、`session/create`、`workspace/follow`、`workspace/create` 和 `workspace/initializeDefault`。目录选择器和创建入口只有在对应处理器强制调用者租户根目录时才可到达。

Session 角色只绑定该用户拥有的 Session，允许列表、历史、事件、分页、projection、观察、状态、等待、控制、prompt、取消、重命名、模型选择、队列更新、fork、附件读取、导出、goal、job、文件引用、上传、skill 目录、问题回答、subagent 控制、已读状态标记、工具结果观察、终端操作、文件读取/列举/搜索/监视、Workspace 成员操作和 Session 通知。文件操作仍受下文租户路径限制约束。

Workspace 角色只绑定该用户拥有的 Workspace，允许 follow、重命名、删除、Workspace 与 Session 重排、归档全部 Session，以及在该 Workspace 中创建 Session。所有未知端点都会被拒绝。设置、插件管理与清单、MCP、连接器账户、账户与 DeepSeek 导入、配置编辑、凭据读写、模型 Provider 设置、原生宿主选择器、遥测密钥和 Liveshare owner 控件都没有绑定。

原始 Fetch 路由绕过 Gateway 调度，因此不能自动继承这一决策。文件上传路由会为指定自有 Session 上的 `fileUploads/upload` 询问策略，Session ZIP 与 Markdown 下载路由会为指定自有 Session 上的 `session/export` 询问策略。没有授权 hook 的精确路由仍仅限 owner。

-----

<a id="workspace-roots-and-path-containment"></a>
## 工作区根目录与路径限制

`workspaceRoot(userId)` 返回绝对路径 `<tenantsRoot>/<userId>/workspace`。`tenantsRoot` 是经过校验的绝对 Cordis Config 值，默认值为 `dshHomePath('tenants')`；修改它会移动新根目录并改变现有用户检查所用的路径。`ensureWorkspaceRoot()` 创建租户目录与工作区，在两层都不跟随符号链接，并验证其规范路径包含关系。

每次用户路径检查都会先用 `realpath` 解析声明路径和最近的存在祖先，再与规范工作区根目录比较。根目录外的绝对路径、`..` 穿越、NUL 输入以及逃出根目录的符号链接都会被拒绝。需要绝对宿主路径的地方会拒绝相对输入。

Workspace 纳管与 Session 创建使用同一包含关系检查。对于 Crypto 用户，即使其他用户已有 Workspace，`workspace/initializeDefault` 也会创建或复用该用户自己的根目录；`workspace.create` 与 `session.create` 拒绝调用者根目录外的路径。Owner 的首次使用 Documents 行为保持不变。

对于 Crypto 用户，目录选择器的列举和创建只在该用户的工作区根目录下运行。列举会用租户根目录替代宿主 home 与祖先面包屑，并省略符号链接解析到根目录外的条目。原生选择器无法把 UI 限制在根目录内，因此策略拒绝 `directoryPicker/pick`，控制器也会拒绝 Crypto 用户的直接调用。

`workspaceFiles` 在文件系统解析后同时检查所属 Session、Session 工作区根目录和用户租户根目录。`read`、`readBytes`、`stat`、`list`、`search` 与 `changes` 会拒绝解析到任一范围之外的路径，包括中间符号链接逃逸。Owner 保留现有无限制读取行为。

`session/attachment` 会授权指定自有 Session；对于 Crypto 用户，还要求所请求的图像或文件引用出现在该 Session 日志的 `user/message` 内容块中。传入其他用户的 Session ID 会被策略拒绝；把其他用户的附件 ID 复制到调用者自己的 Session 请求中会以 `session/attachment-invalid` 拒绝。原始文件上传会先在存储前授权目标 Session，并把回执暂存在该 Session 解析出的 Agent 下。

Terminal Controller 端点通过 `session` 资源解析其 Agent 或 Session 接收方。策略只为自有的 Session 允许这些调用。与所有终端操作一样，其进程仍保有下文限制所述的共享 OS 用户权限。

-----

<a id="session-and-workspace-ownership"></a>
## Session 与 Workspace 归属

Session Controller 会把 Remote 调用中的已认证 `crypto-user` ID 传入 `session.create`。命令选择调用者租户根目录作为默认工作目录，拒绝其范围外的显式 `cwd` 或 Workspace，通过 Gateway 资源拒绝外部或无归属的指定 Session，并把返回的 Session 分配给该用户。只有同一属主才能幂等复用空白 Session。

只有自有源 Session 才允许 `session.fork`。子会话创建后，控制器会把相同属主分配给子 ID。Side conversation 与 rewind 子会话会记录 `parentSession`；租户服务监听串行 `agent/created`，在 Agent 发布完成前把父归属复制到每个派生 Session。Subagent 子会话也使用同一父归属继承。Remote 调用之外创建的顶层 Session 没有已认证用户，因此保持无归属。

Workspace Controller 在 Crypto 用户于租户根目录下创建或复用 Workspace 时分配归属。Workspace 重命名、删除、排序、归档、固定和 Session 放置端点要求自有 Workspace 或自有 Session 资源；重排请求会把锚点 ID 也列为资源，防止使用外部锚点。包含全局 Workspace 或 Session 集合的响应会在返回前把集合过滤为调用者可见 ID。

Workspace 的 `follow` 只发出自有 Workspace 及其自有 Session ID。Session 的 `list`、`search` 与 `control` 通过同一策略过滤。冷 Session 也被覆盖，因为持久归属表独立于 Agent 或 Session 正文是否在线。

-----

<a id="per-user-model-credentials"></a>
## 按用户选择模型凭据

Crypto Auth 根据浏览器会话存储的身份 subject 派生用户 ID。`CryptoAuthRequest` 与 `connection()` 接受可选 `userId`；提供后，只考虑派生用户 ID 匹配的活跃浏览器会话。同时提供浏览器 `sessionId` 和不同 `userId` 会以 `CRYPTO_AUTH_SESSION_INVALID` 失败；没有匹配的用户会话会按未登录失败。两者都省略时保留现有单 subject 选择与歧义失败行为。

`@deepseek-ai/dsh-llm-crypto-platform` 通过 `cryptoTenants.sessionOwner()` 映射模型请求的 Session ID，并把该 `userId` 传入凭据选择。在交互模式下，缺少 Session 属主会以 `ACCOUNT_SIGN_IN_REQUIRED` 失败，而不会选择任意已登录用户的密钥。每个模型请求都从该用户的凭据解析自己的网关基 URL 与请求头；DeepSeek 传输使用请求级基 URL，而不是进程全局的已登录凭据。

凭据刷新标记、401 拒绝、撤销信号和退出登录仍以浏览器会话 ID 为键。刷新或退出一个用户不会改变另一个用户的凭据，也不会中止另一个用户的模型请求。公开状态与错误仍不包含 API 密钥、Cookie、claim 或签名材料。

-----

<a id="owner-and-local-mode-compatibility"></a>
## Owner 与 local 模式兼容

默认 Web profile 在 `local` 模式下使用启动令牌认证。`crypto-auth` 在该模式中不创建凭据存储、交互路由或 Crypto 用户 Peer，因此启动令牌浏览器与 API 仍是 owner Peer。租户服务仍可挂载以保持组合一致，但 owner 决策会绕过它，无归属旧数据仍可见。

Owner Peer 也保留不受限制的 Workspace 与文件行为、任意的首次使用目录选择、全局设置与插件管理，以及现有单用户模型 Provider 路径。Owner 是唯一可以查看租户归属出现之前所创建数据的角色。

-----

<a id="known-limitations"></a>
## 已知限制

- **共享 OS 用户与进程。** 所有用户的 agent、工具、终端和子进程都以 Harness 操作系统用户运行。Agent 工具可以读取租户根目录外的路径，如果知道或发现路径，也能读取共享的 `credentials-local` 文件。租户检查限制的是面向浏览器的 Remote 操作，不限制模型发起的文件系统或 shell 访问。
- **共享凭据文件。** Crypto Auth 在模型授权时只选择所属用户的平台凭据，但 Host 把所有已登录记录保存在由 Harness OS 用户拥有的同一个凭据 Provider 文件中。拥有 OS 用户文件系统访问权的恶意 agent 可以读取其他记录。硬性密钥隔离需要独立 OS 用户或实例以及按用户存储凭据。
- **没有 OS 级执行隔离。** 按用户根目录不是挂载、chroot、沙箱或容器。Bash、文件系统工具、插件、LSP、MCP 服务器和用户终端仍保有普通共享宿主访问权限。要防止一个用户的工作负载检查其他用户的进程、临时文件、凭据或内核可见资源，必须使用按用户容器或 Host 部署。
- **单进程归属。** 存储域和变更失效均在进程内。不支持多个可写 Harness 进程共享一个 tenants 根目录；需要事务型共享归属存储与跨进程失效机制。
- **没有旧数据认领。** 无归属 Session 与 Workspace 会有意对 Crypto 用户隐藏。系统不会根据目录、标题或之前的浏览器身份自动迁移，也不提供可能暴露其他用户历史的认领端点。
- **没有 Session 删除路径。** Session 释放不是删除，因此归属行会保留。以后任何删除操作都必须与权威 Session 数据一起移除该行。

-----

<a id="deployment-guidance"></a>
## 部署指南

使用显式绝对 `tenantsRoot` 挂载 `@deepseek-ai/dsh-crypto-tenant`，该卷必须可由 Harness OS 用户写入。请把它放在各用户工作区目录之外，避免租户用符号链接替换注册表根目录。远程部署应使用浏览目录选择器；原生选择器仍为 owner 专用能力。

配置 mock 或 external Crypto Auth、为每个用户提供稳定 Provider subject、TLS、可信 Host 或 Origin，以及在代理边缘设置 Secure Cookie。不要把仅限 owner 的设置、插件、MCP、连接器、凭据或账户路由暴露给不受信任用户；策略会拒绝它们，客户端界面也应显示拒绝而不是启用这些控件。

为了强多租户安全，应为每个租户部署一个 Harness 进程与 OS 用户，或把每个租户放入具有独立可写卷和凭据存储的容器。反向代理可以把用户路由到实例，但必须认证请求或以其他方式把每个请求绑定到正确实例。共享宿主 P0 部署只适用于用户被信任不会指示 agent 攻击共享 OS 账户的环境。

<a id="dev-note"></a>
## 开发备注

<details>
<summary>维护者工作上下文 — 点击展开</summary>

无。

</details>

<!-- BEGIN GENERATED cordis-surface (gen-cordis-catalog.ts) — do not edit between markers -->

<a id="cordis-surface"></a>

## Cordis API

Generated from source by `scripts/gen-cordis-catalog.ts` (verified fresh by `pnpm run verify-cordis-catalog` in doc-sync; regenerate with `pnpm run gen-cordis-catalog`) — the language sides differ only in locale-specific paired document paths. Signature blocks use a `ts cordis-catalog` fence and keep the original source JSDoc; dispatch modes are defined in the [primer](../cordis-primer.zh.md#dispatch-modes), and the framework-inherited `ctx` API lives in [cordis-api/inherited.md](../cordis-api/inherited.md).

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

Types: [SessionId](core.zh.md) · [WorkspaceId](workspace.zh.md)

Source: [`packages/auth/crypto-tenant/src/index.ts`](../../packages/auth/crypto-tenant/src/index.ts)
<!-- END GENERATED cordis-surface -->
