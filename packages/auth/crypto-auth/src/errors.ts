/** Stable failures owned by Crypto authentication and platform credentials. */
import { HarnessError } from '@deepseek-ai/dsh-error'

/** Machine-routable Crypto authentication failure classes. */
export type CryptoAuthErrorCode =
  | 'CRYPTO_AUTH_INVALID_CONFIG'
  | 'CRYPTO_AUTH_EXTERNAL_ADAPTER_MISSING'
  | 'CRYPTO_AUTH_EXTERNAL_NOT_CONFIGURED'
  | 'CRYPTO_AUTH_SIGN_IN_UNAVAILABLE'
  | 'CRYPTO_AUTH_SIGN_IN_STATE_INVALID'
  | 'CRYPTO_AUTH_SIGN_IN_FAILED'
  | 'CRYPTO_AUTH_SESSION_INVALID'
  | 'CRYPTO_AUTH_SESSION_EXPIRED'
  | 'CRYPTO_AUTH_SESSION_AMBIGUOUS'
  | 'CRYPTO_AUTH_ADAPTER_TIMEOUT'
  | 'CRYPTO_AUTH_ADAPTER_CANCELLED'
  | 'CRYPTO_AUTH_CREDENTIAL_MISSING'
  | 'CRYPTO_AUTH_CREDENTIAL_EXPIRED'
  | 'CRYPTO_AUTH_CREDENTIAL_REJECTED'
  | 'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED'
  | 'CRYPTO_AUTH_QUOTA_EXHAUSTED'
  | 'CRYPTO_AUTH_LOGOUT_FAILED'

/**
 * A visible Crypto authentication or platform-credential failure whose text contains no secret material.
 * @param message - safe explanation and recovery action.
 * @param code - stable failure class.
 * @param options - underlying failure, when safe to retain as a cause.
 */
export class CryptoAuthError extends HarnessError {
  declare readonly code: CryptoAuthErrorCode
  /** Whether retrying the same operation may succeed after a transient adapter or platform failure. */
  readonly retryable: boolean
  /** Whether the failure requires a fresh browser sign-in rather than retrying a model request. */
  readonly sessionExpired: boolean

  constructor(
    message: string,
    code: CryptoAuthErrorCode,
    options?: ErrorOptions & { readonly retryable?: boolean; readonly sessionExpired?: boolean },
  ) {
    super(message, code, options)
    this.name = 'CryptoAuthError'
    this.retryable = options?.retryable ?? false
    this.sessionExpired = options?.sessionExpired ?? code === 'CRYPTO_AUTH_SESSION_EXPIRED'
  }
}
