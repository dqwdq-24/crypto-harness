/**
 * Reads the non-owner caller of the current Remote call.
 * @module @deepseek-ai/dsh-typert-protocol/principal
 */

import type { CryptoUserPrincipal, Principal, RemoteInvocation } from './types.ts'

/** Shape of the stable user identifier used as a Crypto tenant key and path segment. */
export const CRYPTO_USER_ID_PATTERN = /^[0-9a-f]{64}$/u

/**
 * The identity a Remote-call producer records on durable output.
 * @param invocation - `ctx.invocation`; `undefined` outside a Remote call.
 * @returns the caller's principal when it is not the owner; `undefined` for the
 *   owner and for trusted in-process code outside a Remote call.
 */
export function principalOf(invocation: RemoteInvocation | undefined): Principal | undefined {
  const principal = invocation?.peer.principal
  return principal?.kind === 'owner' ? undefined : principal
}

/**
 * Read the Crypto tenant user represented by one Remote invocation.
 * @param invocation - `ctx.invocation`; `undefined` outside a Remote call.
 * @returns the Crypto user principal, or `undefined` for owners, other principal kinds, and in-process calls.
 */
export function cryptoUserOf(invocation: RemoteInvocation | undefined): CryptoUserPrincipal | undefined {
  const principal = invocation?.peer.principal
  return principal?.kind === 'crypto-user' ? principal : undefined
}
