/** Structural recognition of tenant failures without coupling optional peers to one class instance. */
import { errorMessage } from '@deepseek-ai/dsh-error'
import type { CryptoTenantErrorCode } from '@deepseek-ai/dsh-crypto-tenant'

/** Recognized tenant failure fields needed for Localized Remote error mapping. */
export interface CryptoTenantFailure {
  readonly code: CryptoTenantErrorCode
  readonly message: string
}

/**
 * Recognize one tenant-domain failure raised by a separately installed tenant service.
 * @param error - caught rejection from a tenant ownership, path, or config operation.
 * @returns its stable tenant code and message, or `undefined` for unrelated failures.
 */
export function cryptoTenantFailureOf(error: unknown): CryptoTenantFailure | undefined {
  if (typeof error !== 'object' || error === null || !('code' in error)) return undefined
  const message = errorMessage(error)
  switch (error.code) {
    case 'CRYPTO_TENANT_OWNER_CONFLICT':
    case 'CRYPTO_TENANT_OUTSIDE_ROOT':
    case 'CRYPTO_TENANT_INVALID_PATH':
    case 'CRYPTO_TENANT_INVALID_USER':
      return { code: error.code, message }
    default:
      return undefined
  }
}
