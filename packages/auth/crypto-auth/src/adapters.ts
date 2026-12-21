/** Built-in mock and fail-loud external adapters. */
import { CryptoAuthError, type CryptoAuthErrorCode } from './errors.ts'
import type { ResolvedConfig } from './config.ts'
import type {
  CryptoAdapterSession,
  CryptoAuthAdapter,
  CryptoExternalAdapterConfig,
  CryptoPlatformCredential,
  CryptoSignInAction,
  CryptoSignInCompletionRequest,
  CryptoSignInResult,
  CryptoSignInStartRequest,
} from './types.ts'

/** Test clock and identity overrides for the deterministic mock adapter. */
export interface MockCryptoAuthAdapterOptions {
  /** Public identity subject. */
  readonly subject?: string
  /** Public display name. */
  readonly displayName?: string
  /** Model gateway base URL returned in the mock credential. */
  readonly platformBaseUrl?: string
  /** Mock API key retained only by the Host credential store. */
  readonly apiKey?: string
  /** Lifetime from each fetch or refresh. */
  readonly credentialLifetimeMs?: number
  /** Quota status returned with the credential. */
  readonly quotaStatus?: ResolvedConfig['mockQuotaStatus']
  /** Remaining quota when numeric. */
  readonly quotaRemaining?: number
  /** Total quota when numeric. */
  readonly quotaLimit?: number
  /** Quota unit. */
  readonly quotaUnit?: string
  /** Clock override for expiry and refresh tests. */
  readonly now?: () => number
  /** Deterministic failure injection at one adapter operation. */
  readonly fail?: 'start' | 'complete' | 'verify' | 'credential' | 'refresh' | 'logout'
}

function mockCallback(redirectUri: string, state: string, nonce: string): string {
  const query = new URLSearchParams({ state, code: `mock.${nonce}` })
  const path = new URL(redirectUri).pathname
  return `${path}?${query.toString()}`
}

/** Deterministic adapter that exercises the production session, cookie, Connection, and credential flow. */
export class MockCryptoAuthAdapter implements CryptoAuthAdapter {
  readonly id = 'mock'
  private readonly options: Required<Omit<MockCryptoAuthAdapterOptions, 'fail' | 'quotaRemaining' | 'quotaLimit' | 'now'>>
    & Pick<MockCryptoAuthAdapterOptions, 'fail' | 'quotaRemaining' | 'quotaLimit' | 'now'>

  /** @param options - identity, credential, quota, clock, and failure controls. */
  constructor(options: MockCryptoAuthAdapterOptions = {}) {
    this.options = {
      subject: options.subject ?? 'mock-user',
      displayName: options.displayName ?? 'Mock user',
      platformBaseUrl: options.platformBaseUrl ?? 'https://mock-platform.invalid',
      apiKey: options.apiKey ?? 'crypto-mock-api-key',
      credentialLifetimeMs: options.credentialLifetimeMs ?? 3_600_000,
      quotaStatus: options.quotaStatus ?? 'available',
      quotaUnit: options.quotaUnit ?? 'tokens',
      ...options.quotaRemaining === undefined ? {} : { quotaRemaining: options.quotaRemaining },
      ...options.quotaLimit === undefined ? {} : { quotaLimit: options.quotaLimit },
      ...options.fail === undefined ? {} : { fail: options.fail },
      ...options.now === undefined ? {} : { now: options.now },
    }
  }

  /** Mock mode uses its constructor options; no external deployment values are required. */
  configure(_config: CryptoExternalAdapterConfig): void {}

  /** @param request - core state and nonce. @returns a same-origin mock callback navigation. */
  startSignIn(request: CryptoSignInStartRequest): Promise<CryptoSignInAction> {
    return Promise.resolve().then(() => {
      request.signal.throwIfAborted()
      this.failIf('start')
      return { kind: 'redirect', redirectUrl: mockCallback(request.redirectUri, request.state, request.nonce) }
    })
  }

  /** @param request - validated mock callback. @returns the configured deterministic identity. */
  completeSignIn(request: CryptoSignInCompletionRequest): Promise<CryptoSignInResult> {
    return Promise.resolve().then(() => {
      request.signal.throwIfAborted()
      this.failIf('complete')
      if (request.parameters.error !== undefined || request.parameters.code !== `mock.${request.nonce}`) {
        throw new CryptoAuthError(
          'crypto-auth mock sign-in was rejected. Start sign-in again from the login page.',
          'CRYPTO_AUTH_SIGN_IN_FAILED',
        )
      }
      return {
        identity: { subject: this.options.subject, displayName: this.options.displayName },
        claims: { mockSession: `mock-session:${this.options.subject}` },
      }
    })
  }

  /** @param session - stored mock session. @returns whether its mock claim matches the configured subject. */
  verifySession(session: CryptoAdapterSession): Promise<boolean> {
    return Promise.resolve().then(() => {
      session.signal.throwIfAborted()
      this.failIf('verify')
      return session.claims.mockSession === `mock-session:${this.options.subject}`
    })
  }

  /** @param session - revoked mock session. */
  logout(session: CryptoAdapterSession): Promise<void> {
    return Promise.resolve().then(() => {
      session.signal.throwIfAborted()
      this.failIf('logout')
    })
  }

  /** @param session - verified mock session. @returns a fresh mock model credential. */
  fetchCredential(session: CryptoAdapterSession): Promise<CryptoPlatformCredential> {
    return Promise.resolve().then(() => {
      session.signal.throwIfAborted()
      this.failIf('credential')
      return this.credential()
    })
  }

  /** @param session - verified mock session. @returns a replacement mock credential. */
  refreshCredential(
    session: CryptoAdapterSession,
    _rejected: CryptoPlatformCredential | undefined,
  ): Promise<CryptoPlatformCredential> {
    return Promise.resolve().then(() => {
      session.signal.throwIfAborted()
      this.failIf('refresh')
      return this.credential()
    })
  }

  private credential(): CryptoPlatformCredential {
    const now = this.options.now?.() ?? Date.now()
    return {
      baseUrl: this.options.platformBaseUrl,
      apiKey: this.options.apiKey,
      expiresAt: now + this.options.credentialLifetimeMs,
      apiKeyHeader: 'authorization',
      quota: {
        status: this.options.quotaStatus,
        ...this.options.quotaRemaining === undefined ? {} : { remaining: this.options.quotaRemaining },
        ...this.options.quotaLimit === undefined ? {} : { limit: this.options.quotaLimit },
        unit: this.options.quotaUnit,
        detail: 'Deterministic local mock credential',
      },
    }
  }

  private failIf(operation: NonNullable<MockCryptoAuthAdapterOptions['fail']>): void {
    if (this.options.fail !== operation) return
    let code: CryptoAuthErrorCode
    if (operation === 'start' || operation === 'complete') code = 'CRYPTO_AUTH_SIGN_IN_FAILED'
    else if (operation === 'credential' || operation === 'refresh') code = 'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED'
    else if (operation === 'logout') code = 'CRYPTO_AUTH_LOGOUT_FAILED'
    else code = 'CRYPTO_AUTH_SESSION_INVALID'
    throw new CryptoAuthError(
      `crypto-auth mock ${operation} failed by test configuration. Start a fresh mock session.`,
      code,
    )
  }
}

/** External adapter stub whose every protocol operation fails with the missing integration action. */
export class ExternalCryptoAuthAdapterStub implements CryptoAuthAdapter {
  readonly id = 'external-stub'

  /** @param _config - validates that a real adapter remains responsible for honoring deployment values. */
  configure(_config: CryptoExternalAdapterConfig): void {}

  private unavailable(operation: string): CryptoAuthError {
    return new CryptoAuthError(
      `The external Crypto authentication adapter is not implemented for ${operation}. Mount a Cordis service implementing `
      + 'CryptoAuthAdapter and name it in adapterService; do not switch to mock mode for production.',
      'CRYPTO_AUTH_EXTERNAL_NOT_CONFIGURED',
    )
  }

  /** @returns never; external sign-in requires an integration adapter. */
  startSignIn(_request: CryptoSignInStartRequest): Promise<CryptoSignInAction> { return Promise.reject(this.unavailable('sign-in start')) }

  /** @returns never; external callbacks require an integration adapter. */
  completeSignIn(_request: CryptoSignInCompletionRequest): Promise<CryptoSignInResult> { return Promise.reject(this.unavailable('callback completion')) }

  /** @returns never; external session verification requires an integration adapter. */
  verifySession(_session: CryptoAdapterSession): Promise<boolean> { return Promise.reject(this.unavailable('session verification')) }

  /** @returns never; external logout requires an integration adapter. */
  logout(_session: CryptoAdapterSession): Promise<void> { return Promise.reject(this.unavailable('logout')) }

  /** @returns never; external credentials require an integration adapter. */
  fetchCredential(_session: CryptoAdapterSession): Promise<CryptoPlatformCredential> { return Promise.reject(this.unavailable('credential retrieval')) }

  /** @returns never; external credential refresh requires an integration adapter. */
  refreshCredential(
    _session: CryptoAdapterSession,
    _rejected: CryptoPlatformCredential | undefined,
  ): Promise<CryptoPlatformCredential> { return Promise.reject(this.unavailable('credential refresh')) }
}
