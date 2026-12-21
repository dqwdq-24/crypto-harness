import { describe, expect, it } from 'vitest'
import { ExternalCryptoAuthAdapterStub, MockCryptoAuthAdapter } from '../src/index.ts'
import type { CryptoAdapterSession, CryptoSignInCompletionRequest, CryptoSignInStartRequest } from '../src/types.ts'

const signal = new AbortController().signal
const start: CryptoSignInStartRequest = {
  redirectUri: 'http://localhost:3080/auth/crypto/mock/callback',
  state: 'state-value',
  nonce: 'nonce-value',
  signal,
}
const session: CryptoAdapterSession = {
  sessionId: 's_1234567890abcdef',
  identity: { subject: 'mock-user', displayName: 'Mock user' },
  claims: { mockSession: 'mock-session:mock-user' },
  signal,
}

describe('MockCryptoAuthAdapter', () => {
  it('produces a deterministic callback and rejects an invalid code or configured failure', async () => {
    const adapter = new MockCryptoAuthAdapter()
    const action = await adapter.startSignIn(start)
    expect(action).toEqual({
      kind: 'redirect',
      redirectUrl: '/auth/crypto/mock/callback?state=state-value&code=mock.nonce-value',
    })
    const complete: CryptoSignInCompletionRequest = {
      ...start,
      parameters: { state: start.state, code: 'mock.nonce-value' },
    }
    await expect(adapter.completeSignIn(complete)).resolves.toMatchObject({
      identity: { subject: 'mock-user' },
      claims: { mockSession: 'mock-session:mock-user' },
    })
    await expect(adapter.completeSignIn({ ...complete, parameters: { state: start.state, code: 'wrong' } }))
      .rejects.toMatchObject({ code: 'CRYPTO_AUTH_SIGN_IN_FAILED' })
    await expect(new MockCryptoAuthAdapter({ fail: 'refresh' }).refreshCredential(session, undefined))
      .rejects.toMatchObject({ code: 'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED' })
  })

  it('returns configured expiry and quota cases on initial fetch and refresh', async () => {
    let now = 10_000
    const adapter = new MockCryptoAuthAdapter({
      now: () => now,
      credentialLifetimeMs: 5_000,
      apiKey: 'mock-secret',
      quotaStatus: 'low',
      quotaRemaining: 2,
      quotaLimit: 10,
    })
    const initial = await adapter.fetchCredential(session)
    expect(initial).toMatchObject({
      apiKey: 'mock-secret', expiresAt: 15_000, quota: { status: 'low', remaining: 2, limit: 10, unit: 'tokens' },
    })
    now = 20_000
    const refreshed = await adapter.refreshCredential(session, initial)
    expect(refreshed.expiresAt).toBe(25_000)
    expect(await adapter.verifySession(session)).toBe(true)
  })
})

describe('ExternalCryptoAuthAdapterStub', () => {
  it('returns the coded actionable failure for every protocol operation', async () => {
    const adapter = new ExternalCryptoAuthAdapterStub()
    const calls = [
      () => adapter.startSignIn(start),
      () => adapter.completeSignIn({ ...start, parameters: {} }),
      () => adapter.verifySession(session),
      () => adapter.logout(session),
      () => adapter.fetchCredential(session),
      () => adapter.refreshCredential(session, undefined),
    ]
    for (const call of calls) await expect(call()).rejects.toMatchObject({ code: 'CRYPTO_AUTH_EXTERNAL_NOT_CONFIGURED' })
  })
})
