# Crypto authentication and platform credentials

English | [中文](crypto-auth.zh.md)

This subsystem connects a Web browser to an identity provider and to the user's API management platform. The Harness never creates quotas or API keys; after sign-in it obtains the user's model gateway URL, API key, expiry, and quota status and keeps the secret on the Host for model requests.

The real external protocol belongs to a mounted adapter. This repository supplies the provider-neutral session, cookie, route, credential, and model-authorization implementation plus a deterministic mock adapter and a fail-loud external stub. It contains no production issuer URL, client ID, or endpoint assumption.

## Table of Contents

- [Architecture](#architecture)
- [Modes](#modes)
- [Browser session and routes](#browser-session-and-routes)
- [Adapter interface](#adapter-interface)
- [Credential lifecycle](#credential-lifecycle)
- [Model provider](#model-provider)
- [Security rules](#security-rules)
- [Configuration](#configuration)
- [External integration checklist](#external-integration-checklist)
- [Known limitations](#known-limitations)
- [Dev Note](#dev-note)

-----

<a id="architecture"></a>
## Architecture

The system has three modules with separate responsibilities:

| Module | Owns | Does not own |
|---|---|---|
| Harness | Browser session, model selection, model requests, and temporary Host credential use | User registration, quota purchase, or API-key issuance |
| API management platform | User identity integration, purchased quota, model gateway URL, API key, expiry, and revocation | Harness conversations or local browser cookies |
| Chat | Conversation behavior outside the Harness runtime through its own integration | Harness model credentials or sign-in state |

`@deepseek-ai/dsh-crypto-auth` is a Host Cordis plugin. It registers its verifier with `ctx.connection.authentication`, registers exact Web routes on `ctx.webServer`, stores Host-only records through `ctx.credentials`, and exposes a small authenticated Remote namespace for status and explicit refresh. Connection still applies its source, Origin, Host, and Peer policy to every protected application request.

The Web login document is anonymous because the browser has no session yet. A successful callback issues the signed session cookie; the application then loads only after the same verifier admits that cookie through Connection. The status route reads its own cookie for public rendering, but protected RPC, streams, and file routes continue through Connection admission.

In mock and external modes, an unauthenticated `GET /` returns a no-store redirect to `/auth/crypto/login`; an authenticated root request continues to the Web application. Local mode installs no redirect and retains the existing launch-token entry page.

The model provider `@deepseek-ai/dsh-llm-crypto-platform` is a separate Consumer. It asks `ctx.cryptoAuth.authorize(...)` for request headers and never reads the credential store directly. The API-platform protocol therefore stays behind `CryptoAuthAdapter`, while model transport stays behind the LLM adapter registry.

-----

<a id="modes"></a>
## Modes

`crypto-auth` has three deployment modes:

| Mode | Behavior | Default Web composition |
|---|---|---|
| `local` | Leaves launch-token authentication and its browser behavior unchanged. Registers no Crypto provider, cookie, sign-in route, or model credential. | Mounted by default |
| `mock` | Runs the production start, callback, state, CSRF, signed-cookie, Connection, credential-store, refresh, and logout flow with a deterministic local identity and key. | Enabled by the explicit mock overlay |
| `external` | Validates external deployment values, requires a mounted `CryptoAuthAdapter` Cordis service, and delegates protocol operations to it. | No production adapter is mounted by default |

`local` is the default because existing Web launches already receive a launch-token URL. A deployment switches modes in its profile patch; it does not set an environment variable that silently changes authentication.

The mock overlay is `packages/bundle/web-app/crypto-mock.patch.yml`. It disables `authentication-token`, selects `mode: mock`, enables the Crypto Platform model route with one explicit mock model, and sets that model as the default for new Sessions. The overlay is for development and tests only.

-----

<a id="browser-session-and-routes"></a>
## Browser session and routes

The plugin registers these exact public routes in interactive modes:

| Route | Method | Purpose |
|---|---|---|
| `/auth/crypto/login` | `GET`, `HEAD` | Render the Crypto-branded sign-in document with copy selected from all eight shipped locales |
| `/auth/crypto/sign-in` | `POST` | Reject cross-origin starts, create state and nonce, set the short-lived CSRF cookie, and return the adapter redirect |
| Configured callback path, or `/auth/crypto/mock/callback` | `GET` | Validate state, nonce, CSRF cookie, expiry, and single use before completing identity and credential retrieval |
| `/auth/crypto/status` | `GET`, `HEAD` | Return signed-out state or non-secret identity, gateway URL, expiry, readiness, and quota |
| `/auth/crypto/logout` | `POST` | Reject cross-origin requests, revoke the local session, abort carried requests, call adapter logout, and clear the cookie |

The browser session cookie is `crypto-auth-session`. Its value is a random 256-bit token and an HMAC-SHA256 signature. The Host stores only the SHA-256 token lookup key and the session record in the `crypto-auth/sessions` credential grant. The HMAC key is a separate random 256-bit `crypto-auth/session-signing-key` grant.

Session cookies always carry `HttpOnly` and `SameSite=Strict`. They carry `Secure` on an HTTPS listener and whenever `secureCookies` is explicitly enabled for a TLS-terminating proxy. A fresh sign-in rotates the browser's prior session after the replacement commits; logging out removes the record before provider logout and clears the cookie with `Max-Age=0`.

In mock and external modes the session verifier admits a `crypto-user` Peer that participates in forwarded human interactions and stays bound to the signed session token. Local mode keeps the launch-token owner Peer. Logout revokes that Peer and aborts its requests before provider logout.

The pending sign-in cookie is `crypto-auth-signin`, with `HttpOnly`, `SameSite=Lax`, a scoped path, and a lifetime bounded by `signInTtlMs`. `Lax` lets a top-level provider callback return with the cookie while preventing it from accompanying unrelated cross-site subrequests. State, nonce, callback URL, browser transaction, and prior-session rotation reference stay in Host memory for that single pending sign-in.

Every adapter call is bounded by `timeoutMs`. Request cancellation, response closure, session logout, and adapter timeouts produce distinct structured `CryptoAuthError` codes. Error text never includes an API key, cookie, provider code, claim, or client-secret value.

-----

<a id="adapter-interface"></a>
## Adapter interface

An external integration mounts a Cordis plugin that provides the service named by `adapterService` and implements `CryptoAuthAdapter`. The provider must be active before `crypto-auth` activates. If the service is absent, external mode throws `CRYPTO_AUTH_EXTERNAL_ADAPTER_MISSING` at load; it never falls back to mock or local mode.

The core calls `configure(config)` once with validated deployment values. No secret value is in that object: `clientSecretEnv` is only the name of a credential reference that the adapter resolves through `ctx.credentials`.

| Method | Core responsibility | Adapter responsibility |
|---|---|---|
| `configure(config)` | Validates external fields and supplies authoritative endpoints, client identity, callback URL, and timeout | Store the values for its protocol and reject an unsupported combination |
| `startSignIn(request)` | Generates state and nonce, sets the CSRF cookie, validates the returned redirect as an HTTP(S) URL or same-origin path | Build the provider authorization request without issuing browser cookies |
| `completeSignIn(request)` | Consumes state and cookie once, handles provider error callbacks, and passes the original nonce and callback URL | Validate the provider code or response and return identity plus Host-only claims |
| `verifySession(session)` | Supplies session identity, claims, cancellation, and a stable core session ID | Revalidate provider claims and return `false` when they are no longer accepted |
| `logout(session)` | Commits local revocation first, aborts carried requests, clears the browser cookie even on provider failure | Revoke provider-side session or refresh material |
| `fetchCredential(session)` | Calls it before issuing a new browser session and stores the returned key only through `ctx.credentials` | Return the model gateway base URL, key, expiry, quota state, optional header choice, and revision |
| `refreshCredential(session, rejected)` | Coalesces concurrent refresh work per session and commits one replacement | Obtain a replacement after expiry or HTTP 401 and return the same complete credential fields |

Provider claims are a flat record of string, number, boolean, or null values retained only in the Host credential record. They may hold provider refresh material; neither claims nor keys cross the status Remote or HTML route. The adapter must honor `signal`, must not log inputs or outputs containing secrets, and must report failures through the core's coded operation result rather than custom protocol errors.

-----

<a id="credential-lifecycle"></a>
## Credential lifecycle

Sign-in completes in this order:

1. The browser posts to `/auth/crypto/sign-in`; the core stores one pending state and nonce and returns adapter navigation with the CSRF cookie.
2. The provider redirects to the configured callback; the core consumes the transaction only after exact state and signed-cookie checks pass.
3. The adapter returns identity and claims; the core calls `verifySession`, then `fetchCredential`, before creating any browser session.
4. The core writes one grant record containing identity, claims, credential, creation time, and absolute expiry, then returns the signed cookie.

Model authorization performs these checks before releasing a header:

1. Select the signed-in session. An owning tenant `userId` restricts candidates to sessions derived from that user; a specific public session id may also be supplied. Without either, sessions for one provider subject share selection and multiple provider subjects fail with `CRYPTO_AUTH_SESSION_AMBIGUOUS`.
2. Verify adapter claims once in this process, coalescing concurrent checks.
3. Refresh when the credential is within `credentialRefreshSkewMs` of expiry or is marked rejected. Concurrent callers await one refresh.
4. Reject exhausted quota with `CRYPTO_AUTH_QUOTA_EXHAUSTED`.
5. Require an absolute destination on the credential's gateway origin and return either `Authorization: Bearer <key>` or `x-api-key`.

The returned authorization carries a `revoked` signal and an idempotent `reject()` operation. Calling `reject()` marks that exact credential rejected in memory and in the durable record, then starts a coalesced refresh. The process-local marker prevents a resend even if durable marker persistence fails. Logout aborts `revoked` so an active provider request ends and reports that its session was withdrawn.

The no-secret browser status has credential states `ready`, `expired`, `rejected`, or `missing`, plus quota status `available`, `low`, `exhausted`, or `unknown`. Numeric remaining and limit values and a short unit or detail are optional. The API key, provider claims, cookie token, and signing key never appear in this view.

-----

<a id="model-provider"></a>
## Model provider

`@deepseek-ai/dsh-llm-crypto-platform` registers one config-driven provider route. Its `provider`, display name, model catalog, request limits, file limits, and retry policy are Config fields. The model catalog has no vendor default; a deployment supplies the model ids and metadata its platform gateway serves.

For each model request, the plugin maps `LlmRequest.sessionId` through `ctx.cryptoTenants` to the owning `userId`, asks `cryptoAuth.connection(signal, userId)` for that user's gateway URL, and calls `cryptoAuth.authorize(...)` with the same user. The DeepSeek transport uses the request-scoped gateway URL. It uses the existing Messages-compatible `/v1/messages` request encoding; a gateway with another wire protocol needs a model adapter implementing that protocol and using the same authorization seam.

Missing sign-in, expired material, rejected material, and exhausted quota map to visible `LlmError` codes such as `ACCOUNT_SIGN_IN_REQUIRED`, `ACCOUNT_TOKEN_INVALID`, and `ACCOUNT_QUOTA`. A model HTTP 401 calls the authorization's `reject()` and ends the attempt with `ACCOUNT_TOKEN_INVALID`; the next request refreshes. The provider never falls back to `llm-deepseek`, a DeepSeek account, an environment key, or another provider's credential.

The default Web profile leaves this provider disabled. The mock overlay enables it with one model. A real deployment enables it only after selecting an external adapter and providing the platform's model catalog and protocol.

-----

<a id="security-rules"></a>
## Security rules

- The Host validates every adapter-returned gateway URL as HTTP(S), without embedded credentials, query, or fragment. It sends a key only to that URL's exact origin.
- The core owns browser cookies, session IDs, state, nonce, rotation, expiry, CSRF checks, and logout. Adapters cannot issue or rewrite browser cookies.
- The browser receives identity, gateway URL, expiry, readiness, quota metadata, and a public session id. It never receives the API key, adapter claims, signing key, cookie token, or provider authorization code.
- Errors and logs omit credentials. Adapter exceptions are replaced with safe operation text; a cause containing protocol data is not exposed to the browser or placed in a model-visible failure.
- Local revocation commits before provider logout. A provider logout failure is reported as `CRYPTO_AUTH_LOGOUT_FAILED` while the local session stays revoked and the cookie stays cleared.
- `clientSecretEnv` names a credential reference. The secret is read through `ctx.credentials` by the adapter, never stored in the validated provider configuration.
- The only browser assets on the sign-in document are the existing `ui-brand-official` pixel wordmark served through explicit routes; no script or inline event handler is present.
- The sign-in document allows referrers only within its own origin. Its same-origin form therefore submits a verifiable `Origin` instead of `null`, while redirects and cross-origin requests receive no referrer.

-----

<a id="configuration"></a>
## Configuration

The generated [configuration catalog](../config-catalog.md#deepseek-aidsh-crypto-auth) is the exhaustive field and bound reference for `@deepseek-ai/dsh-crypto-auth`. Mode-independent timing fields cover the cookie/session lifetime, idle timeout, sign-in transaction lifetime, adapter timeout, refresh skew, and Secure-cookie override.

External mode requires `issuer` or `baseUrl`, plus `clientId`, `redirectUri`, and `apiCredentialEndpoint`. `clientSecretEnv` and `logoutUrl` are optional. The callback URL must use the advertised origin and path, have a dedicated path, and contain no query or fragment. `adapterService` selects the Cordis service key and defaults to `cryptoAuthExternal`.

Mock mode has explicit identity, display name, gateway URL, non-secret quota, credential lifetime, and mock-key fields. The mock key and gateway URL are deterministic test values, not production defaults. No mock value is used in external or local mode.

-----

<a id="external-integration-checklist"></a>
## External integration checklist

An integration owner provides a plugin package that implements `CryptoAuthAdapter` and registers its instance under the configured Cordis service key. The following example uses illustrative host names only; replace every value with the interfaces supplied by the identity and API-management platforms.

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

The adapter plugin must provide `cryptoAuthExternal` before the `crypto-auth` row activates. Core `crypto-auth` validates and forwards the deployment fields through `configure`; the adapter must not duplicate or ignore them.

The integration owner confirms and implements all of the following:

- [ ] Registration and sign-in protocol: authorization endpoint, response mode, code or assertion semantics, nonce rules, PKCE if the provider requires it, and provider error parameters.
- [ ] Callback validation: exact issuer/audience/client checks, replay protection, state binding through the core transaction, and nonce verification at the provider boundary.
- [ ] Session verification: how stored claims prove that the provider still accepts the identity and how revoked, removed, or expired users are distinguished.
- [ ] Logout and revocation: endpoint, client authentication, idempotency, timeout behavior, and whether local-only logout is acceptable for the platform.
- [ ] Credential retrieval: request and response schema for gateway base URL, API key, expiry, quota status, optional numeric balance, unit, detail, credential revision, and key header convention.
- [ ] Refresh semantics: whether expiry or 401 can refresh without another browser redirect, rotation of refresh material, and behavior when the platform revokes the session.
- [ ] Quota semantics: which status values mean a request may proceed, how low balance is calculated, and which platform response maps to exhausted quota.
- [ ] Model gateway protocol: the gateway's actual request protocol and model catalog. The shipped Crypto Platform plugin uses Messages-compatible `/v1/messages`; a different protocol needs another model adapter that still uses `ctx.cryptoAuth.authorize`.
- [ ] Network and secret handling: trusted origins, proxy/TLS configuration, credential-store availability on every Harness instance, redaction, audit logging, and rotation procedures.
- [ ] Session selection for multi-user deployment: a model request needs an explicit public session id or another trusted Host binding when different provider subjects can be active simultaneously; otherwise the provider fails with `CRYPTO_AUTH_SESSION_AMBIGUOUS`.

The chat module is outside this credential path. If chat needs the same user identity, it receives an integration contract from the API management platform and must not read Harness cookies or stored model keys.

-----

<a id="known-limitations"></a>
## Known limitations

- External identity and API-management protocols remain integration work. The repository intentionally provides no production endpoints or adapter.
- Per-user model credential selection depends on the tenant ownership record for the Session. An unowned Session fails with `ACCOUNT_SIGN_IN_REQUIRED` instead of selecting an arbitrary signed-in user's credential.
- Pending sign-in state is process-local, so a multi-instance deployment needs sticky routing from start through callback until an adapter-level shared transaction store exists.
- The shipped Crypto Platform model route uses the existing Messages-compatible transport. Other model protocols require another adapter.
- Provider session verification is cached for the Harness process after first success; remote revocation is observed on the next refresh or 401 path, not as a background poll.

<!-- BEGIN GENERATED cordis-surface (gen-cordis-catalog.ts) — do not edit between markers -->

<a id="cordis-surface"></a>

## Cordis API

Generated from source by `scripts/gen-cordis-catalog.ts` (verified fresh by `pnpm run verify-cordis-catalog` in doc-sync; regenerate with `pnpm run gen-cordis-catalog`) — the language sides differ only in locale-specific paired document paths. Signature blocks use a `ts cordis-catalog` fence and keep the original source JSDoc; dispatch modes are defined in the [primer](../cordis-primer.md#dispatch-modes), and the framework-inherited `ctx` API lives in [cordis-api/inherited.md](../cordis-api/inherited.md).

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
## Dev Note

<details>
<summary>Working context for maintainers — click to expand</summary>

The external adapter service is resolved by `adapterService` rather than by a fixed provider name. This keeps issuer, client, endpoint, secret-reference, and logout fields authoritative in one validated Config while leaving wire-protocol code in a separately installable plugin.

</details>
