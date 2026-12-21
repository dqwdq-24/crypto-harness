/** Host authentication service, secure session issuance, and model-request authorization. */
import { createHash, randomBytes } from 'node:crypto'
import { Context, Service } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-client-connection'
import type { PeerScope } from '@deepseek-ai/dsh-client-connection'
import type {} from '@deepseek-ai/dsh-credentials'
import { cryptoUserId, cryptoUserPrincipal, isCryptoUserId } from './principal.ts'
import type {} from '@deepseek-ai/dsh-host-webserver'
import type {} from '@deepseek-ai/dsh-web-app'
import { Remote, TypertRemoteService } from '@deepseek-ai/dsh-typert-protocol'
import {
  CRYPTO_AUTH_LOGIN_PATH,
  CRYPTO_AUTH_LOGOUT_PATH,
  CRYPTO_AUTH_MOCK_CALLBACK_PATH,
  CRYPTO_AUTH_STATUS_PATH,
  Config,
  type ResolvedConfig,
  resolveConfig,
} from './config.ts'
import { MockCryptoAuthAdapter } from './adapters.ts'
import { CryptoAuthError } from './errors.ts'
import { daysToMs, CryptoSessionStore, type CryptoAuthHeaders, type CryptoSession } from './session-store.ts'
import type {
  CryptoAdapterSession,
  CryptoAuthAdapter,
  CryptoAuthClientConfig,
  CryptoAuthRequest,
  CryptoAuthStatus,
  CryptoAuthorization,
  CryptoCredentialSummary,
  CryptoExternalAdapterConfig,
  CryptoIdentity,
  CryptoPlatformCredential,
  CryptoSignInAction,
} from './types.ts'
import { CRYPTO_AUTH_CONFIG_GLOBAL } from './types.ts'
import { registerCryptoAuthRoutes } from './http.ts'

declare module '@deepseek-ai/cordis' {
  interface Context {
    /** Provider-neutral browser authentication and model-credential authorization. */
    cryptoAuth: CryptoAuth
  }
}

function isAdapter(value: unknown): value is CryptoAuthAdapter {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Partial<CryptoAuthAdapter>
  return typeof candidate.id === 'string' && candidate.id.length > 0
    && typeof candidate.startSignIn === 'function'
    && typeof candidate.configure === 'function'
    && typeof candidate.completeSignIn === 'function'
    && typeof candidate.verifySession === 'function'
    && typeof candidate.logout === 'function'
    && typeof candidate.fetchCredential === 'function'
    && typeof candidate.refreshCredential === 'function'
}

function credentialFingerprint(credential: CryptoSession['stored']['credential']): string {
  return createHash('sha256')
    .update(credential.baseUrl)
    .update('\0')
    .update(credential.apiKey)
    .update('\0')
    .update(String(credential.expiresAt))
    .update('\0')
    .update(credential.revision ?? '')
    .digest('base64url')
}

function adapterSession(sessionId: string, identity: CryptoIdentity, claims: CryptoSession['stored']['claims'], signal: AbortSignal): CryptoAdapterSession {
  return { sessionId, identity: { ...identity }, claims: { ...claims }, signal }
}

function relativeOrHttpUrl(value: string): boolean {
  if (value.startsWith('/') && !value.startsWith('//')) return true
  try {
    const parsed = new URL(value)
    return (parsed.protocol === 'http:' || parsed.protocol === 'https:')
      && parsed.username.length === 0 && parsed.password.length === 0
  } catch (_invalidRedirectUrl) {
    return false
  }
}

function requiredExternal(value: string | undefined, field: string): string {
  if (value === undefined) {
    throw new CryptoAuthError(`crypto-auth external mode is missing ${field}.`, 'CRYPTO_AUTH_INVALID_CONFIG')
  }
  return value
}

function callbackPath(redirectUri: string, advertisedUrl: string): string {
  const redirect = new URL(redirectUri)
  const advertised = new URL(advertisedUrl)
  if (redirect.origin !== advertised.origin) {
    throw new CryptoAuthError(
      'crypto-auth: external redirectUri must use the same origin as the advertised Web URL.',
      'CRYPTO_AUTH_INVALID_CONFIG',
    )
  }
  const prefix = advertised.pathname === '/' ? '' : advertised.pathname.replace(/\/$/u, '')
  if (prefix.length > 0 && !redirect.pathname.startsWith(`${prefix}/`)) {
    throw new CryptoAuthError(
      'crypto-auth: external redirectUri must be under the advertised Web URL path.',
      'CRYPTO_AUTH_INVALID_CONFIG',
    )
  }
  const path = redirect.pathname.slice(prefix.length)
  if (path === '' || path === '/') {
    throw new CryptoAuthError(
      'crypto-auth: external redirectUri must name a dedicated callback path.',
      'CRYPTO_AUTH_INVALID_CONFIG',
    )
  }
  return path
}

function publicPath(advertisedUrl: string, serverPath: string): string {
  const advertised = new URL(advertisedUrl)
  const prefix = advertised.pathname === '/' ? '' : advertised.pathname.replace(/\/$/u, '')
  return `${prefix}${serverPath}`
}

function rejectionValue(value: unknown, message: string): Error {
  if (value instanceof Error) return value
  return new CryptoAuthError(message, 'CRYPTO_AUTH_ADAPTER_CANCELLED')
}

/** Crypto Harness login, session rotation/revocation, and Host-only platform credential authorization. */
export class CryptoAuth extends TypertRemoteService {
  static inject = ['connection', 'connection.authentication', 'credentials', 'webServer', 'webApp']
  static Config = Config

  private readonly config: ResolvedConfig
  private readonly externalCallbackPath: string | undefined
  private readonly adapter: CryptoAuthAdapter | undefined
  private store: CryptoSessionStore | undefined
  private readonly peers = new Map<string, PeerScope>()
  private readonly peerOwners = new WeakMap<PeerScope, string>()
  private readonly rejected = new Map<string, string>()
  private readonly verified = new Set<string>()
  private readonly verifying = new Map<string, Promise<void>>()
  private readonly refreshing = new Map<string, Promise<CryptoSession>>()
  private disposed = false

  /**
   * Resolve and fail-loud validate deployment configuration before registering services or routes.
   * @param ctx - Host context.
   * @param input - raw Cordis configuration.
   */
  constructor(ctx: Context, input: Config = {}) {
    super(ctx, 'cryptoAuth', { namespace: 'cryptoAuth' })
    this.config = resolveConfig(input, ctx.webServer.protocol)
    this.externalCallbackPath = this.config.mode === 'external'
      ? callbackPath(requiredExternal(this.config.redirectUri, 'redirectUri'), ctx.webApp.getAdvertisedUrl())
      : undefined
    if (this.config.mode === 'external') {
      const candidate: unknown = ctx.get(this.config.adapterService)
      if (!isAdapter(candidate)) {
        throw new CryptoAuthError(
          `crypto-auth: external mode requires a Cordis adapter service named "${this.config.adapterService}". Mount the `
          + 'integration provider and make it a Loader dependency before this row; no silent mock or local fallback is used.',
          'CRYPTO_AUTH_EXTERNAL_ADAPTER_MISSING',
        )
      }
      const external: CryptoExternalAdapterConfig = {
        ...this.config.issuer === undefined ? {} : { issuer: this.config.issuer },
        ...this.config.baseUrl === undefined ? {} : { baseUrl: this.config.baseUrl },
        clientId: requiredExternal(this.config.clientId, 'clientId'),
        ...this.config.clientSecretEnv === undefined ? {} : { clientSecretEnv: this.config.clientSecretEnv },
        redirectUri: requiredExternal(this.config.redirectUri, 'redirectUri'),
        ...this.config.logoutUrl === undefined ? {} : { logoutUrl: this.config.logoutUrl },
        apiCredentialEndpoint: requiredExternal(this.config.apiCredentialEndpoint, 'apiCredentialEndpoint'),
        timeoutMs: this.config.timeoutMs,
      }
      try {
        candidate.configure(external)
      } catch (cause) {
        throw new CryptoAuthError(
          'crypto-auth: the mounted external adapter rejected the validated deployment configuration.',
          'CRYPTO_AUTH_INVALID_CONFIG', { cause },
        )
      }
      this.adapter = candidate
    } else if (this.config.mode === 'mock') {
      this.adapter = new MockCryptoAuthAdapter({
        subject: this.config.mockSubject,
        displayName: this.config.mockDisplayName,
        platformBaseUrl: this.config.mockPlatformBaseUrl,
        apiKey: this.config.mockApiKey,
        credentialLifetimeMs: this.config.mockCredentialLifetimeMs,
        quotaStatus: this.config.mockQuotaStatus,
        quotaUnit: this.config.mockQuotaUnit,
        ...this.config.mockQuotaRemaining === undefined ? {} : { quotaRemaining: this.config.mockQuotaRemaining },
        ...this.config.mockQuotaLimit === undefined ? {} : { quotaLimit: this.config.mockQuotaLimit },
      })
    }
  }

  /** Create persistent session storage and expose only non-local modes on the Wire and Web surfaces. */
  async [Service.init](): Promise<void> {
    const clientConfig: CryptoAuthClientConfig = {
      mode: this.config.mode,
      loginPath: CRYPTO_AUTH_LOGIN_PATH,
      statusPath: CRYPTO_AUTH_STATUS_PATH,
      logoutPath: CRYPTO_AUTH_LOGOUT_PATH,
    }
    this.ctx.on('webserver/index-inject', (table) => {
      table.push({ kind: 'global', name: CRYPTO_AUTH_CONFIG_GLOBAL, value: clientConfig })
    })
    if (this.config.mode === 'local') return
    const store = await CryptoSessionStore.create(this.ctx, {
      lifetimeMs: daysToMs(this.config.cookieMaxAgeDays),
      idleTimeoutMs: this.config.sessionIdleTimeoutMs,
      secure: this.config.secureCookies,
      signInTtlMs: this.config.signInTtlMs,
    })
    this.store = store
    this.ctx.effect(() => () => {
      this.disposed = true
      for (const peer of this.peers.values()) void peer.dispose().catch(() => undefined)
      this.peers.clear()
      this.verified.clear()
      this.rejected.clear()
    }, 'crypto-auth: peer and verification lifetime')
    this.ctx.connection.authentication.register({
      authenticate: request => this.admit(request.headers),
    })
    this.ctx.on('webserver/request', async (request, response, next) => {
      if (request.method !== 'GET' && request.method !== 'HEAD') {
        await next()
        return
      }
      const url = new URL(request.url ?? '/', 'http://crypto-auth.invalid')
      if (url.pathname !== '/' || store.authenticate(request.headers) !== undefined) {
        await next()
        return
      }
      response.writeHead(302, {
        location: publicPath(this.ctx.webApp.getAdvertisedUrl(), CRYPTO_AUTH_LOGIN_PATH),
        'cache-control': 'no-store',
        'referrer-policy': 'no-referrer',
      })
      response.end()
    })
    registerCryptoAuthRoutes(this.ctx, this)
  }

  /** Report whether this deployment has an interactive sign-in surface. @returns true after mock or external initialization. */
  get interactive(): boolean {
    return this.config.mode !== 'local' && this.store !== undefined && !this.disposed
  }

  /**
   * Build the browser cookie deletion used after logout or provider failure.
   * @returns a Set-Cookie value with zero lifetime.
   */
  clearSessionCookie(): string {
    return this.store?.clearSessionCookie() ?? ''
  }

  /** Report the configured deployment mode without exposing any credential. @returns `local`, `mock`, or `external`. */
  get mode(): ResolvedConfig['mode'] {
    return this.config.mode
  }

  /**
   * Read the public sign-in page path, including an advertised reverse-proxy prefix.
   * @returns the browser path for `/auth/crypto/login`.
   */
  loginPath(): string {
    return publicPath(this.ctx.webApp.getAdvertisedUrl(), CRYPTO_AUTH_LOGIN_PATH)
  }

  /**
   * List the exact callback paths owned by the selected interactive adapter.
   * @returns registered provider callback paths.
   */
  callbackPaths(): readonly string[] {
    if (this.config.mode === 'mock') return [CRYPTO_AUTH_MOCK_CALLBACK_PATH]
    if (this.externalCallbackPath !== undefined) return [this.externalCallbackPath]
    return []
  }

  /**
   * Read the current identity and non-secret credential state for an authenticated Remote caller.
   * @throws {CryptoAuthError} code `CRYPTO_AUTH_SESSION_INVALID` when no authenticated session owns the Peer.
   * @returns the browser-safe current session state.
   */
  @Remote
  status(): CryptoAuthStatus {
    const invocation = this.ctx.invocation
    if (invocation === undefined) throw this.signedOutError()
    const hash = this.peerOwners.get(invocation.peer)
    if (hash === undefined) throw this.signedOutError()
    const status = this.statusForHash(hash)
    if (status === undefined) throw this.signedOutError()
    return status
  }

  /**
   * Refresh the authenticated browser session's platform credential and return its public status.
   * @param signal - Remote cancellation.
   * @returns refreshed non-secret session state.
   */
  @Remote
  async refresh(signal: AbortSignal): Promise<CryptoAuthStatus> {
    signal.throwIfAborted()
    const invocation = this.ctx.invocation
    if (invocation === undefined) throw this.signedOutError()
    const hash = this.peerOwners.get(invocation.peer)
    const session = hash === undefined ? undefined : this.store?.list().find(candidate => candidate.tokenHash === hash)
    if (session === undefined) throw this.signedOutError()
    const refreshed = await this.refreshSession(session, signal)
    return this.statusForSession(refreshed, this.config.mode)
  }

  /**
   * Return non-secret status for the public browser status endpoint.
   * @param headers - current browser request headers carrying an optional session cookie.
   * @returns signed-out state or the current public session summary.
   */
  publicStatus(headers: CryptoAuthHeaders): CryptoAuthStatus {
    if (!this.interactive) return { mode: this.config.mode, authenticated: false }
    const session = this.store?.authenticate(headers)
    return session === undefined
      ? { mode: this.config.mode, authenticated: false }
      : this.statusForSession(session, this.config.mode)
  }

  /**
   * Begin sign-in after creating core state, nonce, and a browser-bound short-lived CSRF cookie.
   * @param headers - current browser headers, used to rotate an existing session later.
   * @param signal - request cancellation.
   * @returns an adapter redirect and the Set-Cookie value for the CSRF cookie.
   */
  async startSignIn(headers: CryptoAuthHeaders, signal?: AbortSignal): Promise<{
    readonly action: CryptoSignInAction
    readonly csrfCookie: string
  }> {
    const adapter = this.requireAdapter('sign-in start')
    const store = this.requireStore()
    const existing = store.authenticate(headers)
    let redirectUri = this.config.redirectUri
    if (this.config.mode === 'mock') {
      const advertised = new URL(this.ctx.webApp.getAdvertisedUrl())
      redirectUri = `${advertised.origin}${publicPath(advertised.href, CRYPTO_AUTH_MOCK_CALLBACK_PATH)}`
    }
    if (redirectUri === undefined) {
      throw new CryptoAuthError('External sign-in has no redirectUri configured.', 'CRYPTO_AUTH_SIGN_IN_UNAVAILABLE')
    }
    const pending = store.beginSignIn(redirectUri, existing?.tokenHash, new URL(redirectUri).pathname)
    try {
      const action = await this.adapterCall('sign-in start', 'CRYPTO_AUTH_SIGN_IN_FAILED', combined => adapter.startSignIn({
        redirectUri, state: pending.state, nonce: pending.nonce, signal: combined,
      }), signal)
      if (!relativeOrHttpUrl(action.redirectUrl)) {
        throw new CryptoAuthError(
          'The authentication adapter returned an unsafe sign-in redirect. Use an absolute HTTP(S) URL or a same-origin path.',
          'CRYPTO_AUTH_SIGN_IN_FAILED',
        )
      }
      return { action, csrfCookie: pending.csrfCookie }
    } catch (error) {
      throw error
    }
  }

  /**
   * Complete one provider callback after verifying its state, nonce, and CSRF cookie, then issue a rotating session cookie.
   * @param headers - callback headers carrying the CSRF cookie.
   * @param parameters - validated callback query values.
   * @param signal - request cancellation.
   * @returns the Set-Cookie values that replace the CSRF cookie with the signed session cookie.
   */
  async completeSignIn(
    headers: CryptoAuthHeaders,
    parameters: Readonly<Record<string, string>>,
    signal?: AbortSignal,
  ): Promise<{ readonly sessionCookie: string; readonly clearSignInCookie: string; readonly status: CryptoAuthStatus }> {
    const adapter = this.requireAdapter('callback completion')
    const store = this.requireStore()
    const state = parameters.state
    const pending = state === undefined ? undefined : store.consumeSignIn(headers, state)
    if (pending === undefined) {
      throw new CryptoAuthError(
        'The sign-in response is invalid or expired. Start sign-in again from the login page.',
        'CRYPTO_AUTH_SIGN_IN_STATE_INVALID',
      )
    }
    if (parameters.error !== undefined) {
      throw new CryptoAuthError(
        'The identity provider did not complete sign-in. Start sign-in again or contact the platform administrator.',
        'CRYPTO_AUTH_SIGN_IN_FAILED',
      )
    }
    const provisionalId = `s_${randomBytes(12).toString('base64url')}`
    const result = await this.adapterCall('callback completion', 'CRYPTO_AUTH_SIGN_IN_FAILED', combined => adapter.completeSignIn({
      redirectUri: pending.redirectUri,
      state: pending.state,
      nonce: pending.nonce,
      parameters: { ...parameters },
      signal: combined,
    }), signal)
    if (result.identity.subject.length === 0 || result.identity.displayName.length === 0) {
      throw new CryptoAuthError('The authentication adapter returned an incomplete identity.', 'CRYPTO_AUTH_SIGN_IN_FAILED')
    }
    const context = adapterSession(provisionalId, result.identity, result.claims, AbortSignal.timeout(this.config.timeoutMs))
    const verified = await this.adapterCall('session verification', 'CRYPTO_AUTH_SIGN_IN_FAILED',
      combined => adapter.verifySession({ ...context, signal: combined }), signal)
    if (!verified) {
      throw new CryptoAuthError('The new platform session could not be verified. Sign in again.', 'CRYPTO_AUTH_SIGN_IN_FAILED')
    }
    const credential = await this.adapterCall('credential retrieval', 'CRYPTO_AUTH_SIGN_IN_FAILED',
      combined => adapter.fetchCredential({ ...context, signal: combined }), signal)
    const issued = await store.issue(
      result.identity,
      result.claims,
      credential,
      pending.replaceTokenHash,
      provisionalId,
      pending.cookiePath,
    )
    if (pending.replaceTokenHash !== undefined) await this.disposePeer(pending.replaceTokenHash)
    this.verified.add(provisionalId)
    return {
      sessionCookie: issued.sessionCookie,
      clearSignInCookie: issued.clearSignInCookie,
      status: this.statusForSession(issued.session, this.config.mode),
    }
  }

  /**
   * Revoke the browser session before calling the provider's logout hook and clearing its cookie.
   * @param headers - request headers proving possession of the session cookie.
   * @param signal - request cancellation.
   * @returns the expired session cookie and whether provider-side logout completed.
   */
  async logout(headers: CryptoAuthHeaders, signal?: AbortSignal): Promise<{
    readonly clearSessionCookie: string
    readonly providerRevoked: boolean
  }> {
    const store = this.requireStore()
    const session = store.authenticate(headers)
    const clearSessionCookie = store.clearSessionCookie()
    if (session === undefined) return { clearSessionCookie, providerRevoked: true }
    const adapter = this.requireAdapter('logout')
    await store.revoke(session.tokenHash)
    await this.disposePeer(session.tokenHash)
    this.verified.delete(session.stored.sessionId)
    this.rejected.delete(session.stored.sessionId)
    try {
      await this.adapterCall('logout', 'CRYPTO_AUTH_LOGOUT_FAILED', combined => adapter.logout(
        adapterSession(session.stored.sessionId, session.stored.identity, session.stored.claims, combined),
      ), signal)
      return { clearSessionCookie, providerRevoked: true }
    } catch (_providerLogoutFailed) {
      // Local revocation committed and the cookie is cleared; provider logout failure is reported separately.
      throw new CryptoAuthError(
        'You are signed out of this Harness, but the identity provider could not revoke its session. Retry provider logout from the platform.',
        'CRYPTO_AUTH_LOGOUT_FAILED',
      )
    }
  }

  /**
   * Authorize one model request with the signed-in platform credential.
   * @param request - consumer, absolute destination, optional owning user id, and optional exact public session id.
   * @param signal - caller cancellation.
   * @returns request headers, endpoint, credential metadata, rejection hook, and logout signal.
   * @throws {CryptoAuthError} when no session exists, the credential is expired/unrefreshable, quota is exhausted, or the
   *   destination is outside the platform credential's origin.
   */
  async authorize(request: CryptoAuthRequest, signal?: AbortSignal): Promise<CryptoAuthorization> {
    signal?.throwIfAborted()
    const selected = this.selectSession(request.sessionId, request.userId)
    const session = await this.ensureCredential(selected, signal)
    let destination: URL
    let base: URL
    try {
      destination = new URL(request.destination)
      base = new URL(session.stored.credential.baseUrl)
    } catch (_invalidDestination) {
      throw new CryptoAuthError(
        `${request.consumer}: the model destination must be an absolute HTTP(S) URL under the platform gateway origin.`,
        'CRYPTO_AUTH_CREDENTIAL_MISSING',
      )
    }
    if (destination.username.length > 0 || destination.password.length > 0 || destination.origin !== base.origin) {
      throw new CryptoAuthError(
        `${request.consumer}: the platform credential is issued for ${base.origin} and cannot be sent to ${destination.origin}.`,
        'CRYPTO_AUTH_CREDENTIAL_MISSING',
      )
    }
    const credential = session.stored.credential
    const headers: Record<string, string> = credential.apiKeyHeader === 'x-api-key'
      ? { 'x-api-key': credential.apiKey }
      : { authorization: `Bearer ${credential.apiKey}` }
    const fingerprint = credentialFingerprint(credential)
    let rejected = false
    return {
      endpoint: destination.href,
      headers,
      credential: this.credentialSummary(session),
      revoked: this.requireStore().revocationSignal(session),
      reject: async () => {
        if (rejected) return
        rejected = true
        this.rejected.set(session.stored.sessionId, fingerprint)
        try {
          await this.requireStore().markRejected(session, true)
        } catch (_credentialRejectionPersistFailed) {
          // The process-local marker still prevents resending the rejected key; a later request retries persistence.
        }
        void this.refreshSession(session).catch(() => undefined)
      },
    }
  }

  /**
   * Resolve the currently ready model gateway base URL for a provider's connection setup.
   * @param signal - caller cancellation.
   * @param userId - optional owning Crypto user id restricting credential selection.
   * @returns the selected signed-in platform gateway base URL.
   */
  async connection(signal?: AbortSignal, userId?: string): Promise<{ readonly baseUrl: string }> {
    signal?.throwIfAborted()
    const selected = this.selectSession(undefined, userId)
    const session = await this.ensureCredential(selected, signal)
    return { baseUrl: session.stored.credential.baseUrl }
  }

  /**
   * Confirm an existing browser session without mutating provider state.
   * @param headers - browser headers carrying the signed session cookie.
   * @returns the Host-only session when its cookie and idle/absolute lifetimes remain valid.
   */
  authenticate(headers: CryptoAuthHeaders): CryptoSession | undefined {
    return this.store?.authenticate(headers)
  }

  private admit(headers: CryptoAuthHeaders): PeerScope | undefined {
    const session = this.store?.authenticate(headers)
    if (session === undefined) return undefined
    const existing = this.peers.get(session.tokenHash)
    if (existing !== undefined && !existing.signal.aborted) return existing
    const peer = this.ctx.connection.createPeer({
      principal: cryptoUserPrincipal(session.stored.identity),
    })
    this.peers.set(session.tokenHash, peer)
    this.peerOwners.set(peer, session.tokenHash)
    peer.signal.addEventListener('abort', () => {
      if (this.peers.get(session.tokenHash) === peer) this.peers.delete(session.tokenHash)
    }, { once: true })
    return peer
  }

  private async disposePeer(hash: string): Promise<void> {
    const peer = this.peers.get(hash)
    if (peer === undefined) return
    this.peers.delete(hash)
    await peer.dispose()
  }

  private selectSession(sessionId?: string, userId?: string): CryptoSession {
    const store = this.requireStore()
    const now = Date.now()
    let owner: string | undefined
    if (userId !== undefined) {
      if (!isCryptoUserId(userId)) throw this.signedOutError()
      owner = userId
    }
    const active = store.list().filter(session =>
      session.stored.expiresAt > now && session.lastSeenAt + this.config.sessionIdleTimeoutMs > now)
    const sessions = owner === undefined
      ? active
      : active.filter(session => cryptoUserId(session.stored.identity.subject) === owner)
    if (sessionId !== undefined) {
      const selected = sessions.find(session => session.stored.sessionId === sessionId)
      if (selected !== undefined) return selected
      throw new CryptoAuthError(
        'The requested Crypto authentication session is no longer active. Sign in again.',
        'CRYPTO_AUTH_SESSION_INVALID', { sessionExpired: true },
      )
    }
    if (sessions.length === 0) throw this.signedOutError()
    if (owner !== undefined) {
      return sessions.reduce((latest, session) => session.lastSeenAt > latest.lastSeenAt ? session : latest)
    }
    const subjects = new Set(sessions.map(session => session.stored.identity.subject))
    if (subjects.size > 1) {
      throw new CryptoAuthError(
        'More than one API-platform user is signed in to this Harness. Bind the model request to a public session id before retrying.',
        'CRYPTO_AUTH_SESSION_AMBIGUOUS',
      )
    }
    return sessions.reduce((latest, session) => session.lastSeenAt > latest.lastSeenAt ? session : latest)
  }

  private async ensureCredential(initial: CryptoSession, signal?: AbortSignal): Promise<CryptoSession> {
    let session = initial
    await this.ensureVerified(session, signal)
    const fingerprint = credentialFingerprint(session.stored.credential)
    const rejected = this.rejected.get(session.stored.sessionId) === fingerprint || session.stored.credential.rejectedAt !== undefined
    if (rejected || session.stored.credential.expiresAt <= Date.now() + this.config.credentialRefreshSkewMs) {
      session = await this.refreshSession(session, signal)
    }
    if (session.stored.credential.quota.status === 'exhausted') {
      throw new CryptoAuthError(
        'The API management platform reports exhausted model quota. Add quota on the platform, then retry the request.',
        'CRYPTO_AUTH_QUOTA_EXHAUSTED',
      )
    }
    if (session.stored.credential.expiresAt <= Date.now()) {
      throw new CryptoAuthError(
        'The model API credential is expired and could not be refreshed. Sign in again on the API management platform.',
        'CRYPTO_AUTH_CREDENTIAL_EXPIRED', { sessionExpired: true },
      )
    }
    return session
  }

  private async ensureVerified(session: CryptoSession, signal?: AbortSignal): Promise<void> {
    if (this.verified.has(session.stored.sessionId)) return
    let pending = this.verifying.get(session.stored.sessionId)
    if (pending === undefined) {
      const adapter = this.requireAdapter('session verification')
      const revocation = this.requireStore().revocationSignal(session)
      pending = this.adapterCall(
        'session verification',
        'CRYPTO_AUTH_SESSION_INVALID',
        combined => adapter.verifySession(adapterSession(
          session.stored.sessionId, session.stored.identity, session.stored.claims, combined,
        )),
        revocation,
      ).then((valid) => {
        if (!valid) {
          throw new CryptoAuthError(
            'The API management platform no longer accepts this session. Sign in again.',
            'CRYPTO_AUTH_SESSION_EXPIRED', { sessionExpired: true },
          )
        }
        this.verified.add(session.stored.sessionId)
      }).finally(() => { this.verifying.delete(session.stored.sessionId) })
      this.verifying.set(session.stored.sessionId, pending)
    }
    await this.wait(pending, signal)
  }

  private refreshSession(session: CryptoSession, signal?: AbortSignal): Promise<CryptoSession> {
    if (session.stored.credential.quota.status === 'exhausted') {
      return Promise.reject(new CryptoAuthError(
        'The API management platform reports exhausted model quota. Add quota before refreshing.',
        'CRYPTO_AUTH_QUOTA_EXHAUSTED',
      ))
    }
    const existing = this.refreshing.get(session.stored.sessionId)
    if (existing !== undefined) return this.wait(existing, signal)
    const adapter = this.requireAdapter('credential refresh')
    const store = this.requireStore()
    const revocation = store.revocationSignal(session)
    const current = session.stored.credential
    const persisted: CryptoPlatformCredential = {
      baseUrl: current.baseUrl,
      apiKey: current.apiKey,
      expiresAt: current.expiresAt,
      quota: current.quota,
      apiKeyHeader: current.apiKeyHeader,
      ...current.revision === undefined ? {} : { revision: current.revision },
    }
    const refresh = this.adapterCall(
      'credential refresh',
      'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED',
      combined => adapter.refreshCredential(adapterSession(
        session.stored.sessionId, session.stored.identity, session.stored.claims, combined,
      ), persisted),
      revocation,
    ).then(async (replacement) => {
      const updated = await store.replaceCredential(session, replacement)
      this.rejected.delete(session.stored.sessionId)
      try { await store.markRejected(updated, false) }
      catch (_rejectionMarkerClearFailed) {
        // The durable replacement is authoritative; a stale marker only causes one harmless refresh on the next request.
      }
      return updated
    }).finally(() => { this.refreshing.delete(session.stored.sessionId) })
    this.refreshing.set(session.stored.sessionId, refresh)
    return this.wait(refresh, signal)
  }

  private wait<T>(pending: Promise<T>, signal?: AbortSignal): Promise<T> {
    if (signal === undefined) return pending
    signal.throwIfAborted()
    return new Promise<T>((resolve, reject) => {
      const abort = (): void => {
        reject(rejectionValue(signal.reason, 'Crypto authentication request was cancelled.'))
      }
      signal.addEventListener('abort', abort, { once: true })
      pending.then((value) => {
        signal.removeEventListener('abort', abort)
        if (!signal.aborted) resolve(value)
      }, (cause: unknown) => {
        signal.removeEventListener('abort', abort)
        reject(rejectionValue(cause, 'Crypto authentication request failed.'))
      })
    })
  }

  private async adapterCall<T>(
    operation: string,
    failureCode: 'CRYPTO_AUTH_SIGN_IN_FAILED' | 'CRYPTO_AUTH_SESSION_INVALID'
      | 'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED' | 'CRYPTO_AUTH_LOGOUT_FAILED',
    action: (signal: AbortSignal) => Promise<T>,
    signal?: AbortSignal,
  ): Promise<T> {
    signal?.throwIfAborted()
    const timeout = new AbortController()
    const combined = signal === undefined ? timeout.signal : AbortSignal.any([signal, timeout.signal])
    let timer: NodeJS.Timeout | undefined
    const deadline = new Promise<never>((_, reject) => {
      timer = setTimeout(() => {
        timeout.abort(new CryptoAuthError(`The authentication adapter timed out during ${operation}.`, 'CRYPTO_AUTH_ADAPTER_TIMEOUT', { retryable: true }))
        reject(new CryptoAuthError(
          `The authentication adapter timed out during ${operation}. Retry the action or check the platform connection.`,
          'CRYPTO_AUTH_ADAPTER_TIMEOUT', { retryable: true },
        ))
      }, this.config.timeoutMs).unref()
    })
    try {
      return await Promise.race([action(combined), deadline])
    } catch (_adapterFailed) {
      if (timeout.signal.aborted) throw timeout.signal.reason
      if (signal?.aborted === true) throw new CryptoAuthError(
        `The authentication adapter was cancelled during ${operation}.`,
        'CRYPTO_AUTH_ADAPTER_CANCELLED',
      )
      throw new CryptoAuthError(
        `The authentication adapter failed during ${operation}. Check the adapter configuration and platform availability.`,
        failureCode, { retryable: true },
      )
    } finally {
      clearTimeout(timer)
    }
  }

  private requireAdapter(operation: string): CryptoAuthAdapter {
    if (this.adapter === undefined) {
      const guidance = this.config.mode === 'local'
        ? 'Local mode continues to use the launch-token provider.'
        : 'Mount a CryptoAuthAdapter service before enabling external mode.'
      throw new CryptoAuthError(
        `Crypto ${operation} is unavailable in ${this.config.mode} mode. ${guidance}`,
        this.config.mode === 'local' ? 'CRYPTO_AUTH_SIGN_IN_UNAVAILABLE' : 'CRYPTO_AUTH_EXTERNAL_NOT_CONFIGURED',
      )
    }
    return this.adapter
  }

  private requireStore(): CryptoSessionStore {
    if (this.store === undefined || this.disposed) throw this.signedOutError()
    return this.store
  }

  private signedOutError(): CryptoAuthError {
    return new CryptoAuthError('Sign in to Crypto Harness to use the API management platform.', 'CRYPTO_AUTH_SESSION_INVALID')
  }

  private statusForHash(hash: string): CryptoAuthStatus | undefined {
    const found = this.store?.get(hash)
    if (found === undefined || found.stored.expiresAt <= Date.now()
      || found.lastSeenAt + this.config.sessionIdleTimeoutMs <= Date.now()) return undefined
    return this.statusForSession(found, this.config.mode)
  }

  private statusForSession(session: CryptoSession, mode: ResolvedConfig['mode']): CryptoAuthStatus {
    return {
      mode,
      authenticated: true,
      sessionId: session.stored.sessionId,
      identity: { ...session.stored.identity },
      credential: this.credentialSummary(session),
      expiresAt: session.stored.expiresAt,
    }
  }

  private credentialSummary(session: CryptoSession): CryptoCredentialSummary {
    const credential = session.stored.credential
    const rejected = this.rejected.get(session.stored.sessionId) === credentialFingerprint(credential)
      || credential.rejectedAt !== undefined
    let state: CryptoCredentialSummary['state']
    if (rejected) state = 'rejected'
    else if (credential.expiresAt <= Date.now()) state = 'expired'
    else state = 'ready'
    return {
      baseUrl: credential.baseUrl,
      expiresAt: credential.expiresAt,
      state,
      quota: { ...credential.quota },
      ...credential.revision === undefined ? {} : { revision: credential.revision },
    }
  }
}

export { Config, resolveConfig } from './config.ts'
export type { Config as CryptoAuthConfig, ResolvedConfig } from './config.ts'
export { CryptoAuthError } from './errors.ts'
export type { CryptoAuthErrorCode } from './errors.ts'
export { cryptoUserId } from './principal.ts'
export type { CryptoUserPrincipal } from '@deepseek-ai/dsh-typert-protocol'
export { ExternalCryptoAuthAdapterStub, MockCryptoAuthAdapter } from './adapters.ts'
export type { MockCryptoAuthAdapterOptions } from './adapters.ts'
export { CRYPTO_AUTH_CONFIG_GLOBAL } from './types.ts'
export type * from './types.ts'
export default CryptoAuth
