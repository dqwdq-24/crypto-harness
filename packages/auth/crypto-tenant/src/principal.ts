/** Crypto tenant user-id validation. */
import { CRYPTO_USER_ID_PATTERN } from '@deepseek-ai/dsh-typert-protocol'
import { CryptoTenantError } from './error.ts'

/**
 * Validate a derived Crypto user identifier before it names durable data or a path.
 * @param userId - candidate user identifier.
 * @returns the unchanged valid identifier.
 * @throws {CryptoTenantError} code `CRYPTO_TENANT_INVALID_USER` when it is not a derived user id.
 */
export function assertCryptoUserId(userId: string): string {
  if (!CRYPTO_USER_ID_PATTERN.test(userId)) {
    throw new CryptoTenantError(
      'The Crypto tenant user identifier is invalid. Sign in again or restore the tenant records.',
      'CRYPTO_TENANT_INVALID_USER',
    )
  }
  return userId
}
