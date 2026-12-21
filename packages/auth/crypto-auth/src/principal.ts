/** Stable Crypto tenant identity derived from a verified adapter subject. */
import { createHash } from 'node:crypto'
import { CRYPTO_USER_ID_PATTERN, type CryptoUserPrincipal } from '@deepseek-ai/dsh-typert-protocol'
import { CryptoAuthError } from './errors.ts'
import type { CryptoIdentity } from './types.ts'

/**
 * Derive the stable tenant identifier for one provider-scoped subject.
 * @param subject - non-empty stable subject returned by the authentication adapter.
 * @returns a 64-character lowercase SHA-256 hex identifier safe on every supported filesystem.
 * @throws {CryptoAuthError} code `CRYPTO_AUTH_SIGN_IN_FAILED` when the subject is empty or contains NUL.
 */
export function cryptoUserId(subject: string): string {
  if (subject.length === 0 || subject.includes('\0')) {
    throw new CryptoAuthError(
      'Crypto authentication returned an invalid empty or NUL-containing subject.',
      'CRYPTO_AUTH_SIGN_IN_FAILED',
    )
  }
  return createHash('sha256').update(subject, 'utf8').digest('hex')
}

/**
 * Test whether a value has the exact stable user-id encoding.
 * @param userId - candidate owning user id.
 * @returns whether it can name a Crypto tenant user.
 */
export function isCryptoUserId(userId: string): boolean {
  return CRYPTO_USER_ID_PATTERN.test(userId)
}

/**
 * Build the principal admitted for a Crypto Auth browser session.
 * @param identity - verified adapter identity.
 * @returns a principal containing the stable user id, subject, and optional display name.
 */
export function cryptoUserPrincipal(identity: CryptoIdentity): CryptoUserPrincipal {
  return {
    kind: 'crypto-user',
    userId: cryptoUserId(identity.subject),
    subject: identity.subject,
    displayName: identity.displayName,
  }
}
