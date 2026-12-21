/** Stable failures owned by Crypto tenant ownership and path containment. */
import { HarnessError } from '@deepseek-ai/dsh-error'

/** Machine-routable Crypto tenant failure classes. */
export type CryptoTenantErrorCode =
  | 'CRYPTO_TENANT_INVALID_CONFIG'
  | 'CRYPTO_TENANT_INVALID_USER'
  | 'CRYPTO_TENANT_INVALID_PATH'
  | 'CRYPTO_TENANT_OUTSIDE_ROOT'
  | 'CRYPTO_TENANT_OWNER_CONFLICT'

/**
 * A visible tenant configuration, identity, ownership, or containment failure.
 * @param message - safe explanation and recovery action.
 * @param code - stable failure class.
 * @param options - optional underlying failure retained as a cause.
 */
export class CryptoTenantError extends HarnessError {
  declare readonly code: CryptoTenantErrorCode

  constructor(message: string, code: CryptoTenantErrorCode, options?: ErrorOptions) {
    super(message, code, options)
    this.name = 'CryptoTenantError'
  }
}
