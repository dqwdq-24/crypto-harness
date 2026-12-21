# Crypto 认证与平台凭据

[English](crypto-auth.md) | 中文

该子系统把 Web 浏览器连接到身份提供方和用户的 API 管理平台。Harness 不创建额度或 API 密钥；登录后，它获取用户的模型网关 URL、API 密钥、到期时间和额度状态，并把密钥保留在 Host 上供模型请求使用。

真实外部协议归已挂载适配器所有。本仓库提供供应商中立的会话、Cookie、路由、凭据和模型授权实现，以及确定性的 Mock 适配器和显式失败的 external 桩。它不包含生产 issuer URL、client ID 或端点假设。

## 目录

- [架构](#architecture)
- [模式](#modes)
- [浏览器会话与路由](#browser-session-and-routes)
- [适配器接口](#adapter-interface)
- [凭据生命周期](#credential-lifecycle)
- [模型 Provider](#model-provider)
- [安全规则](#security-rules)
- [配置](#configuration)
- [外部集成检查清单](#external-integration-checklist)
- [已知限制](#known-limitations)
- [开发备注](#dev-note)

-----

<a id="architecture"></a>
## 架构

系统有三个职责分离的模块：

| 模块 | 负责 | 不负责 |
|---|---|---|
| Harness | 浏览器会话、模型选择、模型请求以及 Host 内的临时凭据使用 | 用户注册、额度购买或 API 密钥签发 |
| API 管理平台 | 用户身份集成、已购额度、模型网关 URL、API 密钥、到期与吊销 | Harness 对话或本地浏览器 Cookie |
| Chat | 通过自身集成在 Harness 运行时之外提供的对话行为 | Harness 模型凭据或登录状态 |

`@deepseek-ai/dsh-crypto-auth` 是 Host Cordis 插件。它把验证器登记到 `ctx.connection.authentication`，在 `ctx.webServer` 上登记精确 Web 路由，通过 `ctx.credentials` 保存仅限 Host 的记录，并为状态和显式刷新公开一个小的已认证 Remote 命名空间。Connection 仍对所有受保护应用请求应用其来源、Origin、Host 和 Peer 策略。

Web 登录文档是匿名的，因为浏览器尚无会话。成功回调签发已签名会话 Cookie；只有同一验证器随后通过 Connection 接纳该 Cookie，应用才会加载。状态路由会为公开渲染读取自己的 Cookie，但受保护 RPC、流和文件路由仍经过 Connection 接纳。

在 mock 与 external 模式中，未认证的 `GET /` 返回禁止缓存的 `/auth/crypto/login` 重定向；已认证根请求继续到 Web 应用。Local 模式不安装重定向，并保留现有启动 token 入口页。

模型 Provider `@deepseek-ai/dsh-llm-crypto-platform` 是独立 Consumer。它向 `ctx.cryptoAuth.authorize(...)` 请求请求头，从不直接读取凭据存储。因此 API 平台协议留在 `CryptoAuthAdapter` 后面，模型传输留在 LLM 适配器注册表后面。

-----

<a id="modes"></a>
## 模式

`crypto-auth` 有三种部署模式：

| 模式 | 行为 | 默认 Web 组合 |
|---|---|---|
| `local` | 保持启动 token 认证及其浏览器行为不变。不登记 Crypto Provider、Cookie、登录路由或模型凭据。 | 默认挂载 |
| `mock` | 使用确定性本地身份和密钥运行生产级 start、callback、state、CSRF、签名 Cookie、Connection、凭据存储、刷新和 logout 流程。 | 由显式 Mock overlay 启用 |
| `external` | 校验外部部署值，要求挂载 `CryptoAuthAdapter` Cordis 服务，并把协议操作委托给它。 | 默认不挂载生产适配器 |

`local` 是默认值，因为现有 Web 启动已经获得启动 token URL。部署在 profile patch 中切换模式；不会通过环境变量静默改变认证。

Mock overlay 是 `packages/bundle/web-app/crypto-mock.patch.yml`。它禁用 `authentication-token`，选择 `mode: mock`，启用带一个显式 Mock 模型的 Crypto Platform 模型路由，并把该模型设为新 Session 的默认模型。该 overlay 仅用于开发和测试。

-----

<a id="browser-session-and-routes"></a>
## 浏览器会话与路由

插件在交互模式中登记以下精确公开路由：

| 路由 | 方法 | 用途 |
|---|---|---|
| `/auth/crypto/login` | `GET`、`HEAD` | 渲染 Crypto 品牌登录文档，并从全部八种随附语言中选择文案 |
| `/auth/crypto/sign-in` | `POST` | 拒绝跨源启动，创建 state 与 nonce，设置短时 CSRF Cookie，并返回适配器重定向 |
| 已配置的回调路径或 `/auth/crypto/mock/callback` | `GET` | 在校验 state、nonce、CSRF Cookie、到期与一次性使用后完成身份和凭据获取 |
| `/auth/crypto/status` | `GET`、`HEAD` | 返回未登录状态，或非机密身份、网关 URL、到期、就绪状态和额度 |
| `/auth/crypto/logout` | `POST` | 拒绝跨源请求，撤销本地会话，中止携带请求，调用适配器 logout 并清除 Cookie |

浏览器会话 Cookie 是 `crypto-auth-session`。其值包含随机的 256 位 token 和 HMAC-SHA256 签名。Host 只把 SHA-256 token 查找键和会话记录保存在 `crypto-auth/sessions` 凭据 grant 中。HMAC 密钥是独立的随机 256 位 `crypto-auth/session-signing-key` grant。

会话 Cookie 总是携带 `HttpOnly` 和 `SameSite=Strict`。HTTPS 监听器和显式为 TLS 终止代理启用 `secureCookies` 时，它们携带 `Secure`。新的登录会在替换记录提交后轮换浏览器旧会话；退出登录先在 Provider logout 前删除记录，再用 `Max-Age=0` 清除 Cookie。

在 mock 与 external 模式中，会话验证器会接纳一个参与转发人工交互的 `crypto-user` Peer，并将其绑定到已签名会话令牌。Local 模式保留启动令牌 owner Peer。退出登录会在 Provider logout 前撤销该 Peer 并中止其请求。

待完成登录 Cookie 是 `crypto-auth-signin`，携带 `HttpOnly`、`SameSite=Lax`、限定路径，以及由 `signInTtlMs` 约束的寿命。`Lax` 允许顶层 Provider 回调携带该 Cookie，同时阻止它随无关跨站子请求发送。State、nonce、回调 URL、浏览器事务和旧会话轮换引用在该单次待完成登录期间只保存在 Host 内存中。

每次适配器调用都受 `timeoutMs` 约束。请求取消、响应关闭、会话退出和适配器超时产生不同的结构化 `CryptoAuthError` 代码。错误文本绝不包含 API 密钥、Cookie、Provider code、claim 或客户端密钥值。

-----

<a id="adapter-interface"></a>
## 适配器接口

外部集成挂载一个 Cordis 插件，由它提供 `adapterService` 指定的服务并实现 `CryptoAuthAdapter`。Provider 必须在 `crypto-auth` 激活前就绪。服务缺失时，external 模式在加载期间抛出 `CRYPTO_AUTH_EXTERNAL_ADAPTER_MISSING`；绝不回退到 mock 或 local 模式。

核心调用一次 `configure(config)`，传入已校验的部署值。该对象中没有机密值：`clientSecretEnv` 只是适配器通过 `ctx.credentials` 解析的凭据引用名。

| 方法 | 核心职责 | 适配器职责 |
|---|---|---|
| `configure(config)` | 校验外部字段并提供权威端点、客户端身份、回调 URL 和超时 | 为自身协议保存这些值，并拒绝不支持的组合 |
| `startSignIn(request)` | 生成 state 与 nonce，设置 CSRF Cookie，校验返回重定向为 HTTP(S) URL 或同源路径 | 构造 Provider 授权请求，不签发浏览器 Cookie |
| `completeSignIn(request)` | 一次性消费 state 和 Cookie，处理 Provider 错误回调，传入原始 nonce 和回调 URL | 校验 Provider code 或响应，并返回身份与仅限 Host 的 claims |
| `verifySession(session)` | 提供会话身份、claims、取消信号和稳定核心会话 ID | 重新校验 Provider claims，已不再接受时返回 `false` |
| `logout(session)` | 先提交本地撤销，中止携带请求，即使 Provider 失败也清除浏览器 Cookie | 撤销 Provider 侧会话或刷新材料 |
| `fetchCredential(session)` | 在签发新浏览器会话前调用，并只通过 `ctx.credentials` 保存返回密钥 | 返回模型网关 base URL、密钥、到期、额度状态、可选请求头选择和修订号 |
| `refreshCredential(session, rejected)` | 按会话合并并发刷新工作并提交一个替换值 | 在到期或 HTTP 401 后获取替换值，并返回相同的完整凭据字段 |

Provider claims 是仅保存在 Host 凭据记录中的字符串、数字、布尔值或 null 扁平记录。它们可以包含 Provider 刷新材料；claims 和密钥都不会经过状态 Remote 或 HTML 路由。适配器必须响应 `signal`，不得记录含机密的输入或输出，并必须通过核心的编码操作结果而不是自定义协议错误报告失败。

-----

<a id="credential-lifecycle"></a>
## 凭据生命周期

登录按以下顺序完成：

1. 浏览器向 `/auth/crypto/sign-in` 发送 POST；核心保存一个待完成 state 与 nonce，并返回适配器导航和 CSRF Cookie。
2. Provider 重定向到已配置回调；核心只在精确 state 和签名 Cookie 校验通过后消费事务。
3. 适配器返回身份与 claims；核心在创建任何浏览器会话前调用 `verifySession`，再调用 `fetchCredential`。
4. 核心写入一条包含身份、claims、凭据、创建时间和绝对到期的 grant 记录，然后返回签名 Cookie。

模型授权在释放请求头前执行以下检查：

1. 选择已登录会话。所属租户 `userId` 会把候选限制为由该用户派生的会话；也可以提供指定公开会话 id。两者都未提供时，同一 Provider subject 的会话共享选择，多个 Provider subject 以 `CRYPTO_AUTH_SESSION_AMBIGUOUS` 失败。
2. 每个进程验证一次适配器 claims，并合并并发检查。
3. 凭据接近 `credentialRefreshSkewMs` 到期或被标记拒绝时刷新。并发调用方等待同一次刷新。
4. 额度耗尽时以 `CRYPTO_AUTH_QUOTA_EXHAUSTED` 拒绝。
5. 要求绝对目标位于凭据所属网关 origin，并返回 `Authorization: Bearer <key>` 或 `x-api-key`。

返回的授权携带 `revoked` 信号和幂等 `reject()` 操作。调用 `reject()` 会在内存和持久记录中把该精确凭据标记为拒绝，然后启动合并刷新。即使持久标记失败，进程内标记也阻止重发。Logout 会中止 `revoked`，使活跃 Provider 请求结束并报告其会话已撤回。

无机密浏览器状态包含凭据状态 `ready`、`expired`、`rejected` 或 `missing`，以及额度状态 `available`、`low`、`exhausted` 或 `unknown`。数字余额与限额以及简短单位或详情是可选的。API 密钥、Provider claims、Cookie token 和签名密钥绝不出现于此视图。

-----

<a id="model-provider"></a>
## 模型 Provider

`@deepseek-ai/dsh-llm-crypto-platform` 登记一条配置驱动的 Provider 路由。其 `provider`、显示名称、模型目录、请求限制、文件限制和重试策略都是 Config 字段。模型目录没有供应商默认值；部署提供其平台网关所服务模型的 id 和元数据。

对于每个模型请求，插件通过 `ctx.cryptoTenants` 把 `LlmRequest.sessionId` 映射为所属 `userId`，向 `cryptoAuth.connection(signal, userId)` 询问该用户的网关 URL，并使用同一用户调用 `cryptoAuth.authorize(...)`。DeepSeek 传输使用请求级网关 URL 和现有 Messages 兼容 `/v1/messages` 请求编码；使用另一种线上协议的网关需要实现该协议并使用同一授权 seam 的模型适配器。

未登录、材料过期、材料被拒绝和额度耗尽映射为可见 `LlmError` 代码，例如 `ACCOUNT_SIGN_IN_REQUIRED`、`ACCOUNT_TOKEN_INVALID` 和 `ACCOUNT_QUOTA`。模型 HTTP 401 调用授权的 `reject()`，并以 `ACCOUNT_TOKEN_INVALID` 结束本次尝试；下一请求会刷新。Provider 绝不回退到 `llm-deepseek`、DeepSeek 账号、环境密钥或其他 Provider 凭据。

默认 Web profile 禁用此 Provider。Mock overlay 用一个模型启用它。真实部署只在选择 external 适配器并提供平台模型目录与协议后启用它。

-----

<a id="security-rules"></a>
## 安全规则

- Host 校验每个适配器返回的网关 URL 为 HTTP(S)，不含内嵌凭据、查询或 fragment。它只把密钥发送到该 URL 的精确 origin。
- 核心拥有浏览器 Cookie、会话 ID、state、nonce、轮换、到期、CSRF 检查和 logout。适配器不能签发或重写浏览器 Cookie。
- 浏览器接收身份、网关 URL、到期、就绪状态、额度元数据和公开会话 id。它绝不接收 API 密钥、适配器 claims、签名密钥、Cookie token 或 Provider 授权 code。
- 错误和日志不包含凭据。适配器异常被替换为安全操作文本；包含协议数据的 cause 不暴露给浏览器，也不进入模型可见失败。
- 本地撤销在 Provider logout 前提交。Provider logout 失败报告为 `CRYPTO_AUTH_LOGOUT_FAILED`，而本地会话保持撤销、Cookie 保持已清除。
- `clientSecretEnv` 指定一个凭据引用。密钥由适配器通过 `ctx.credentials` 读取，绝不保存在已校验 Provider 配置中。
- 登录文档上唯一的浏览器资源是通过显式路由提供的现有 `ui-brand-official` 像素字标；不存在脚本或内联事件处理器。
- 登录文档只允许同源引用。因此，其同源表单会提交可验证的 `Origin`，而不是 `null`，而重定向和跨源请求不会携带来源地址。

-----

<a id="configuration"></a>
## 配置

生成的[配置目录](../config-catalog.zh.md#deepseek-aidsh-crypto-auth)是 `@deepseek-ai/dsh-crypto-auth` 完整字段与边界参考。与模式无关的时间字段覆盖 Cookie/会话寿命、空闲超时、登录事务寿命、适配器超时、刷新提前量和 Secure Cookie 覆盖。

External 模式要求 `issuer` 或 `baseUrl`，以及 `clientId`、`redirectUri` 和 `apiCredentialEndpoint`。`clientSecretEnv` 与 `logoutUrl` 可选。回调 URL 必须使用公布的 origin 与路径，具有专用路径，且不含查询或 fragment。`adapterService` 选择 Cordis 服务键，默认值为 `cryptoAuthExternal`。

Mock 模式具有显式身份、显示名称、网关 URL、非机密额度、凭据寿命和 Mock 密钥字段。Mock 密钥和网关 URL 是确定性测试值，不是生产默认值。Mock 值不会用于 external 或 local 模式。

-----

<a id="external-integration-checklist"></a>
## 外部集成检查清单

集成负责人提供实现 `CryptoAuthAdapter` 的插件包，并在已配置 Cordis 服务键下登记其实例。以下示例只使用示意主机名；请把每个值替换为身份与 API 管理平台提供的接口。

```yaml
- id: company-platform-adapter
  name: '@company/crypto-platform-adapter'
  config:
    clientSecretEnv: COMPANY_PLATFORM_CLIENT_SECRET
- id: crypto-auth
  config:
    mode: external
    issuer: https://identity.example
    baseUrl: https://api-management.example
    clientId: harness-web
    clientSecretEnv: COMPANY_PLATFORM_CLIENT_SECRET
    redirectUri: https://harness.example/auth/crypto/callback
    apiCredentialEndpoint: https://api-management.example/credentials/current
    adapterService: cryptoAuthExternal
```

适配器插件必须在 `crypto-auth` 行激活前提供 `cryptoAuthExternal`。核心 `crypto-auth` 通过 `configure` 校验并转发部署字段；适配器不得重复定义或忽略它们。

集成负责人确认并实现以下全部事项：

- [ ] 注册与登录协议：授权端点、响应模式、code 或 assertion 语义、nonce 规则、Provider 要求的 PKCE，以及 Provider 错误参数。
- [ ] 回调校验：精确 issuer/audience/client 检查、重放保护、通过核心事务的 state 绑定，以及 Provider 边界的 nonce 校验。
- [ ] 会话校验：已存 claims 如何证明 Provider 仍接受该身份，以及如何区分已撤销、已删除或已过期用户。
- [ ] Logout 与撤销：端点、客户端认证、幂等性、超时行为，以及平台是否接受仅本地 logout。
- [ ] 凭据获取：网关 base URL、API 密钥、到期、额度状态、可选数字余额、单位、详情、凭据修订和密钥请求头约定的请求与响应 schema。
- [ ] 刷新语义：到期或 401 是否无需再次浏览器重定向即可刷新、刷新材料轮换，以及平台撤销会话时的行为。
- [ ] 额度语义：哪些状态值表示请求可继续、低余额如何计算，以及哪个平台响应映射为额度耗尽。
- [ ] 模型网关协议：网关实际请求协议和模型目录。随附 Crypto Platform 插件使用 Messages 兼容 `/v1/messages`；不同协议需要仍使用 `ctx.cryptoAuth.authorize` 的另一个模型适配器。
- [ ] 网络与密钥处理：受信 origin、代理/TLS 配置、每个 Harness 实例上的凭据存储可用性、脱敏、审计日志和轮换流程。
- [ ] 多用户部署的会话选择：当多个不同 Provider subject 可同时活跃时，模型请求需要显式公开会话 id 或其他受信 Host 绑定；否则 Provider 以 `CRYPTO_AUTH_SESSION_AMBIGUOUS` 失败。

Chat 模块在此凭据路径之外。如果 Chat 需要同一用户身份，它从 API 管理平台获得集成 contract，不得读取 Harness Cookie 或已存模型密钥。

-----

<a id="known-limitations"></a>
## 已知限制

- 外部身份与 API 管理协议仍属于集成工作。本仓库有意不提供生产端点和适配器。
- 按用户选择模型凭据依赖 Session 的租户归属记录。无归属 Session 会以 `ACCOUNT_SIGN_IN_REQUIRED` 失败，而不会选择任意已登录用户的凭据。
- 待完成登录状态是进程内的，因此多实例部署在提供适配器级共享事务存储前，需要在 start 到 callback 之间使用粘性路由。
- 随附 Crypto Platform 模型路由使用现有 Messages 兼容传输。其他模型协议需要另一个适配器。
- 首次成功后，Provider 会话校验在 Harness 进程内缓存；远程撤销在下次刷新或 401 路径观察，不进行后台轮询。

<!-- BEGIN GENERATED cordis-surface (gen-cordis-catalog.ts) — do not edit between markers -->

<a id="cordis-surface"></a>

## Cordis API

Generated from source by `scripts/gen-cordis-catalog.ts` (verified fresh by `pnpm run verify-cordis-catalog` in doc-sync; regenerate with `pnpm run gen-cordis-catalog`) — the language sides differ only in locale-specific paired document paths. Signature blocks use a `ts cordis-catalog` fence and keep the original source JSDoc; dispatch modes are defined in the [primer](../cordis-primer.zh.md#dispatch-modes), and the framework-inherited `ctx` API lives in [cordis-api/inherited.md](../cordis-api/inherited.md).

<a id="ctxcryptoauth--cryptoauth"></a>

### `ctx.cryptoAuth` — `CryptoAuth`

Crypto Harness login, session rotation/revocation, and Host-only platform credential authorization.

```ts cordis-catalog
/**
 * Build the browser cookie deletion used after logout or provider failure.
 * @returns a Set-Cookie value with zero lifetime.
 */
clearSessionCookie(): string

/**
 * Read the public sign-in page path, including an advertised reverse-proxy prefix.
 * @returns the browser path for `/auth/crypto/login`.
 */
loginPath(): string

/**
 * List the exact callback paths owned by the selected interactive adapter.
 * @returns registered provider callback paths.
 */
callbackPaths(): readonly string[]

/**
 * Read the current identity and non-secret credential state for an authenticated Remote caller.
 * @throws {CryptoAuthError} code `CRYPTO_AUTH_SESSION_INVALID` when no authenticated session owns the Peer.
 * @returns the browser-safe current session state.
 */
@Remote status(): CryptoAuthStatus

/**
 * Refresh the authenticated browser session's platform credential and return its public status.
 * @param signal - Remote cancellation.
 * @returns refreshed non-secret session state.
 */
@Remote async refresh(signal: AbortSignal): Promise<CryptoAuthStatus>

/**
 * Return non-secret status for the public browser status endpoint.
 * @param headers - current browser request headers carrying an optional session cookie.
 * @returns signed-out state or the current public session summary.
 */
publicStatus(headers: CryptoAuthHeaders): CryptoAuthStatus

/**
 * Begin sign-in after creating core state, nonce, and a browser-bound short-lived CSRF cookie.
 * @param headers - current browser headers, used to rotate an existing session later.
 * @param signal - request cancellation.
 * @returns an adapter redirect and the Set-Cookie value for the CSRF cookie.
 */
async startSignIn(headers: CryptoAuthHeaders, signal?: AbortSignal): Promise<{ readonly action: CryptoSignInAction readonly csrfCookie: string }>

/**
 * Complete one provider callback after verifying its state, nonce, and CSRF cookie, then issue a rotating session cookie.
 * @param headers - callback headers carrying the CSRF cookie.
 * @param parameters - validated callback query values.
 * @param signal - request cancellation.
 * @returns the Set-Cookie values that replace the CSRF cookie with the signed session cookie.
 */
async completeSignIn( headers: CryptoAuthHeaders, parameters: Readonly<Record<string, string>>, signal?: AbortSignal, ): Promise<{ readonly sessionCookie: string; readonly clearSignInCookie: string; readonly status: CryptoAuthStatus }>

/**
 * Revoke the browser session before calling the provider's logout hook and clearing its cookie.
 * @param headers - request headers proving possession of the session cookie.
 * @param signal - request cancellation.
 * @returns the expired session cookie and whether provider-side logout completed.
 */
async logout(headers: CryptoAuthHeaders, signal?: AbortSignal): Promise<{ readonly clearSessionCookie: string readonly providerRevoked: boolean }>

/**
 * Authorize one model request with the signed-in platform credential.
 * @param request - consumer, absolute destination, optional owning user id, and optional exact public session id.
 * @param signal - caller cancellation.
 * @returns request headers, endpoint, credential metadata, rejection hook, and logout signal.
 * @throws {CryptoAuthError} when no session exists, the credential is expired/unrefreshable, quota is exhausted, or the
 *   destination is outside the platform credential's origin.
 */
async authorize(request: CryptoAuthRequest, signal?: AbortSignal): Promise<CryptoAuthorization>

/**
 * Resolve the currently ready model gateway base URL for a provider's connection setup.
 * @param signal - caller cancellation.
 * @param userId - optional owning Crypto user id restricting credential selection.
 * @returns the selected signed-in platform gateway base URL.
 */
async connection(signal?: AbortSignal, userId?: string): Promise<{ readonly baseUrl: string }>

/**
 * Confirm an existing browser session without mutating provider state.
 * @param headers - browser headers carrying the signed session cookie.
 * @returns the Host-only session when its cookie and idle/absolute lifetimes remain valid.
 */
authenticate(headers: CryptoAuthHeaders): CryptoSession | undefined
```

Source: [`packages/auth/crypto-auth/src/index.ts`](../../packages/auth/crypto-auth/src/index.ts)
<!-- END GENERATED cordis-surface -->

<a id="dev-note"></a>
## 开发备注

<details>
<summary>维护者的工作上下文——点击展开</summary>

外部适配器服务通过 `adapterService` 而不是固定 Provider 名称解析。这样 issuer、client、endpoint、密钥引用和 logout 在单一已校验 Config 中保持权威，而线上协议代码留在可单独安装的插件中。

</details>
