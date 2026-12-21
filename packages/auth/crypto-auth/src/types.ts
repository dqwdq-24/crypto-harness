/** Provider-neutral login, session, quota, and model-credential types. */

/** Browser index-injection key carrying non-secret auth mode and route information. */
export const CRYPTO_AUTH_CONFIG_GLOBAL = 'CRYPTO_HARNESS_AUTH_CONFIG'

/** Authentication mode selected by deployment configuration. */
export type CryptoAuthMode = 'local' | 'mock' | 'external'

/** Quota availability reported by the API management platform. */
export type CryptoQuotaStatus = 'available' | 'low' | 'exhausted' | 'unknown'

/** Non-secret quota facts safe to show in the browser. */
export interface CryptoQuotaSummary {
  /** Whether a model request may spend quota. */
  readonly status: CryptoQuotaStatus
  /** Remaining amount when the platform reports a numeric balance. */
  readonly remaining?: number | undefined
  /** Purchased or included amount when reported. */
  readonly limit?: number | undefined
  /** Unit of {@link remaining} and {@link limit}, such as tokens or currency. */
  readonly unit?: string | undefined
  /** Short non-secret platform explanation. */
  readonly detail?: string | undefined
}

/** Public identity returned by an authentication adapter. */
export interface CryptoIdentity {
  /** Stable subject identifier scoped to the configured provider. */
  readonly subject: string
  /** Safe display name or label for the signed-in user. */
  readonly displayName: string
}

/** Primitive adapter claims retained only in the Host credential store. */
export type CryptoSessionClaim = string | number | boolean | null

/** Opaque adapter claims used to verify or refresh the provider session. */
export type CryptoSessionClaims = Readonly<Record<string, CryptoSessionClaim>>

/** Identity and adapter claims produced by a completed sign-in. */
export interface CryptoSignInResult {
  /** Signed-in user identity. */
  readonly identity: CryptoIdentity
  /** Opaque protocol claims retained only on the Host. */
  readonly claims: CryptoSessionClaims
}

/** Request passed to an adapter when beginning browser sign-in. */
export interface CryptoSignInStartRequest {
  /** Provider callback URL the adapter may place in its authorization request. */
  readonly redirectUri: string
  /** Core-generated opaque OAuth/OpenID-style state value. */
  readonly state: string
  /** Core-generated nonce the adapter may bind into its protocol request. */
  readonly nonce: string
  /** Cancels the adapter operation. */
  readonly signal: AbortSignal
}

/** Browser navigation returned by an adapter's sign-in start. */
export type CryptoSignInAction =
  | { readonly kind: 'redirect'; readonly redirectUrl: string }

/** Validated callback values supplied to an adapter after core state and CSRF checks pass. */
export interface CryptoSignInCompletionRequest {
  /** Provider callback URL configured for this deployment. */
  readonly redirectUri: string
  /** State value matched against the pending core transaction. */
  readonly state: string
  /** Nonce originally supplied to {@link CryptoAuthAdapter.startSignIn}. */
  readonly nonce: string
  /** Complete query parameters supplied by the provider callback. */
  readonly parameters: Readonly<Record<string, string>>
  /** Cancels the adapter operation. */
  readonly signal: AbortSignal
}

/** Host-only session context supplied when verifying or refreshing provider state. */
export interface CryptoAdapterSession {
  /** Opaque core session identifier, never the browser cookie. */
  readonly sessionId: string
  /** Provider identity bound to this session. */
  readonly identity: CryptoIdentity
  /** Claims returned during sign-in and retained only by the Host credential store. */
  readonly claims: CryptoSessionClaims
  /** Cancels the operation or aborts it when the browser session is revoked. */
  readonly signal: AbortSignal
}

/** Model gateway credential returned by an API management adapter. */
export interface CryptoPlatformCredential {
  /** Absolute HTTP(S) model gateway base URL. */
  readonly baseUrl: string
  /** Secret API key; kept in the Host credential store and sent only to {@link baseUrl}'s origin. */
  readonly apiKey: string
  /** Unix milliseconds after which the key is no longer usable. */
  readonly expiresAt: number
  /** Current quota state. */
  readonly quota: CryptoQuotaSummary
  /** Header used to carry the key; omitted adapters use `authorization` Bearer format. */
  readonly apiKeyHeader?: 'authorization' | 'x-api-key' | undefined
  /** Platform revision used to reject stale refreshes and 401 invalidations. */
  readonly revision?: string | undefined
}

/** Validated deployment values handed to a mounted external protocol adapter, without secret values. */
export interface CryptoExternalAdapterConfig {
  /** Identity-provider issuer root when configured. */
  readonly issuer?: string | undefined
  /** API-platform base root when distinct from the issuer. */
  readonly baseUrl?: string | undefined
  /** External client identifier. */
  readonly clientId: string
  /** Credential-reference name for the client secret; resolve the value through `ctx.credentials`. */
  readonly clientSecretEnv?: string | undefined
  /** Absolute callback URL served by this Harness. */
  readonly redirectUri: string
  /** Optional provider logout or revocation URL. */
  readonly logoutUrl?: string | undefined
  /** Absolute platform API credential endpoint. */
  readonly apiCredentialEndpoint: string
  /** Deadline applied by the core to every adapter method. */
  readonly timeoutMs: number
}

/**
 * Provider protocol adapter for identity and API-management credentials.
 *
 * `startSignIn` and `completeSignIn` exchange the provider's authorization protocol. The core creates and
 * validates state, nonce, the short-lived CSRF cookie, and the final session cookie; adapters never issue
 * browser cookies. `verifySession` revalidates persisted provider claims before credential access. `logout`
 * revokes provider-side state after local revocation is committed. `fetchCredential` obtains the model gateway
 * credential, and `refreshCredential` returns a replacement after expiry or a 401 rejection. Implementations
 * must honour `signal`, bound network work with the deployment timeout, and never log keys, cookies, codes,
 * verifier values, or adapter claims.
 */
export interface CryptoAuthAdapter {
  /** Stable adapter identifier used in safe diagnostics. */
  readonly id: string
  /**
   * Receive this Harness's validated deployment values before any protocol operation. The adapter stores these facts
   * for its methods and must not log secret references or exchange them for secret values here.
   * @param config - provider endpoints, client identifier, callback, and timeouts; no secret value is present.
   */
  configure(config: CryptoExternalAdapterConfig): void
  /**
   * Build the provider authorization navigation for a core-generated state and nonce.
   * @param request - callback URL, state, nonce, and cancellation.
   * @returns an HTTP(S) redirect or a same-origin path navigation.
   */
  startSignIn(request: CryptoSignInStartRequest): Promise<CryptoSignInAction>
  /**
   * Exchange a provider callback after the core has validated state and the CSRF cookie.
   * @param request - callback parameters and the original nonce and redirect URI.
   * @returns provider identity and opaque Host-only claims.
   */
  completeSignIn(request: CryptoSignInCompletionRequest): Promise<CryptoSignInResult>
  /**
   * Revalidate a stored provider session.
   * @param session - identity, claims, session id, and cancellation.
   * @returns true when the provider still accepts the session.
   */
  verifySession(session: CryptoAdapterSession): Promise<boolean>
  /**
   * Revoke provider-side session state. Local revocation already committed before this call.
   * @param session - revoked session facts and cancellation.
   */
  logout(session: CryptoAdapterSession): Promise<void>
  /**
   * Read the model gateway credential for the signed-in identity.
   * @param session - verified provider session.
   * @returns a complete model credential and non-secret quota metadata.
   */
  fetchCredential(session: CryptoAdapterSession): Promise<CryptoPlatformCredential>
  /**
   * Refresh an expired or rejected credential.
   * @param session - verified provider session.
   * @param rejected - the credential being replaced; absent for proactive expiry refresh.
   * @returns a replacement credential.
   */
  refreshCredential(
    session: CryptoAdapterSession,
    rejected: CryptoPlatformCredential | undefined,
  ): Promise<CryptoPlatformCredential>
}

/** Credential metadata that may cross the Remote boundary. */
export interface CryptoCredentialSummary {
  /** Absolute model gateway base URL. */
  readonly baseUrl: string
  /** Unix milliseconds when the current credential expires. */
  readonly expiresAt: number
  /** Model request readiness derived without revealing the key. */
  readonly state: 'ready' | 'expired' | 'rejected' | 'missing'
  /** Non-secret platform quota state. */
  readonly quota: CryptoQuotaSummary
  /** Platform credential revision when supplied. */
  readonly revision?: string | undefined
}

/** Client-safe authentication state returned by the authenticated Remote API and public status route. */
export interface CryptoAuthStatus {
  /** Configured deployment mode. */
  readonly mode: CryptoAuthMode
  /** Current browser session state. */
  readonly authenticated: boolean
  /** Public opaque session identifier for diagnostics; never a cookie or provider token. */
  readonly sessionId?: string
  /** Signed-in user identity. */
  readonly identity?: CryptoIdentity
  /** Current model credential metadata, without its key. */
  readonly credential?: CryptoCredentialSummary
  /** Session expiry in Unix milliseconds. */
  readonly expiresAt?: number
}

/** Request to authorize one model-provider outbound request. */
export interface CryptoAuthRequest {
  /** Requesting plugin name used in safe diagnostics. */
  readonly consumer: string
  /** Absolute URL or base URL of the model gateway request. */
  readonly destination: string
  /**
   * Owning Crypto user id. When supplied, only browser sessions signed in as
   * that user are candidates for credential selection.
   */
  readonly userId?: string
  /**
   * Specific public session identifier. Omitted requests use the authenticated sessions only when they identify
   * one provider subject; multiple provider subjects fail instead of selecting another user's credential.
   */
  readonly sessionId?: string
}

/** Request-ready platform credential. Contains secret request headers and must never be serialized to a Client. */
export interface CryptoAuthorization {
  /** Absolute URL the request is safe to send to. */
  readonly endpoint: string
  /** Request headers ready to send. */
  readonly headers: Readonly<Record<string, string>>
  /** Non-secret credential metadata captured with the headers. */
  readonly credential: CryptoCredentialSummary
  /**
   * Invalidate this exact credential after an upstream HTTP 401. The method contains storage failures and refreshes
   * the credential for the next request; it never exposes or logs the rejected key.
   * @returns settlement after the credential is marked rejected or refreshed.
   */
  reject(): Promise<void>
  /** Aborts when the browser session is signed out while a request may still carry its credential. */
  readonly revoked: AbortSignal
}

/** Authentication facts exposed to browser plugins through index injection; never contains credentials. */
export interface CryptoAuthClientConfig {
  /** Active deployment mode. */
  readonly mode: CryptoAuthMode
  /** Page that presents the sign-in action in mock or external mode. */
  readonly loginPath: string
  /** Public status endpoint. */
  readonly statusPath: string
  /** Authenticated browser cookie logout endpoint. */
  readonly logoutPath: string
}
