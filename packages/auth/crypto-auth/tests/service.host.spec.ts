import { afterEach, describe, expect, it, vi } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import { ConnectionAuthentication } from '@deepseek-ai/dsh-client-connection'
import { MockCryptoAuthAdapter, CryptoAuthError, cryptoUserId, resolveConfig } from '../src/index.ts'
import { mountCryptoAuth, type MountedCryptoAuth } from './harness.ts'
import { TwoUserAdapter } from './two-user-adapter.ts'

const mounted: MountedCryptoAuth[] = []

afterEach(async () => {
  vi.restoreAllMocks()
  for (const subject of mounted.splice(0)) await subject.ctx.fiber.dispose()
})

async function subject(
  config: Parameters<typeof mountCryptoAuth>[0] = {},
  options: Parameters<typeof mountCryptoAuth>[1] = {},
): Promise<MountedCryptoAuth> {
  const value = await mountCryptoAuth(config, options)
  mounted.push(value)
  return value
}

describe('CryptoAuth browser session contract', () => {
  it('keeps local mode from registering a second provider or any interactive route', async () => {
    const value = await mountCryptoAuth({ mode: 'local' })
    mounted.push(value)
    expect(value.routes).toHaveLength(0)
    expect(value.ctx.get('cryptoAuth')?.interactive).toBe(false)
    expect(value.authenticate({})).toBeUndefined()
    expect((await value.requestRoot()).passed).toBe(true)
    await expect(value.call('/auth/crypto/status')).rejects.toThrow('missing route')
    expect(() => cryptoUserId('')).toThrow('invalid empty or NUL-containing subject')
    expect(() => cryptoUserId('bad\0subject')).toThrow('invalid empty or NUL-containing subject')
  })

  it('runs mock start, callback, signed cookie, Connection admission, credential read, and logout through the real flow', async () => {
    const logged = [
      vi.spyOn(console, 'log').mockImplementation(() => {}),
      vi.spyOn(console, 'warn').mockImplementation(() => {}),
      vi.spyOn(console, 'error').mockImplementation(() => {}),
    ]
    const value = await subject({ mockApiKey: 'secret-platform-key-123', secureCookies: true })
    const login = await value.call('/auth/crypto/login')
    expect(login.status).toBe(200)
    expect(login.headers['referrer-policy']).toBe('same-origin')
    expect(login.body).toContain('<meta name="referrer" content="same-origin">')
    const signedIn = await value.signIn()
    expect(signedIn.start.status).toBe(303)
    expect(signedIn.csrfCookie).toMatch(/^crypto-auth-signin=/)
    expect(signedIn.callback.status).toBe(303)
    expect(signedIn.sessionCookie).toMatch(/^crypto-auth-session=/)
    const cookies = signedIn.callback.headers['set-cookie']
    expect(Array.isArray(cookies)).toBe(true)
    const sessionHeader = (cookies as string[]).find(cookie => cookie.startsWith('crypto-auth-session='))!
    expect(sessionHeader).toContain('HttpOnly')
    expect(sessionHeader).toContain('SameSite=Strict')
    expect(sessionHeader).toContain('Secure')
    expect(signedIn.csrfCookie).not.toContain('secret-platform-key')

    const peer = value.authenticate({ cookie: signedIn.sessionCookie })
    expect(peer?.principal).toEqual({
      kind: 'crypto-user',
      userId: cryptoUserId('mock-user'),
      subject: 'mock-user',
      displayName: 'Mock user',
    })
    expect(peer?.interactions).toBe('answer')
    expect(value.authenticate({ cookie: signedIn.sessionCookie })).toBe(peer)
    expect((await value.requestRoot({ cookie: signedIn.sessionCookie })).passed).toBe(true)
    expect(await value.requestRoot()).toMatchObject({
      passed: false,
      response: { status: 302, headers: { location: '/auth/crypto/login' } },
    })

    const status = await value.call('/auth/crypto/status', { headers: { cookie: signedIn.sessionCookie } })
    expect(status.status).toBe(200)
    const state = JSON.parse(status.body) as Record<string, unknown>
    expect(state).toMatchObject({
      mode: 'mock',
      authenticated: true,
      identity: { subject: 'mock-user', displayName: 'Mock user' },
      credential: { baseUrl: 'https://mock-platform.invalid', state: 'ready', quota: { status: 'available' } },
    })
    expect(status.body).not.toContain('secret-platform-key-123')

    const authorization = await value.ctx.get('cryptoAuth')!.authorize({ consumer: 'test', destination: 'https://mock-platform.invalid/v1/messages' })
    expect(authorization.headers).toEqual({ authorization: 'Bearer secret-platform-key-123' })
    expect(authorization.revoked.aborted).toBe(false)
    expect(authorization.endpoint).toBe('https://mock-platform.invalid/v1/messages')

    const loggedOut = await value.call('/auth/crypto/logout', {
      method: 'POST',
      headers: { cookie: signedIn.sessionCookie, origin: 'http://localhost:3080' },
    })
    expect(loggedOut.status).toBe(200)
    expect(JSON.parse(loggedOut.body)).toEqual({ ok: true, providerRevoked: true })
    expect(String(loggedOut.headers['set-cookie'])).toContain('Max-Age=0')
    expect(peer?.signal.aborted).toBe(true)
    expect(authorization.revoked.aborted).toBe(true)
    expect(value.authenticate({ cookie: signedIn.sessionCookie })).toBeUndefined()
    expect(JSON.stringify(logged.map(spy => spy.mock.calls))).not.toContain('secret-platform-key-123')
  })

  it('rejects tampered state, replayed callbacks, and cross-origin start or logout requests', async () => {
    const value = await subject()
    const start = await value.call('/auth/crypto/sign-in', { method: 'POST', headers: { origin: 'http://localhost:3080' } })
    const csrf = String(start.headers['set-cookie']).split(';', 1)[0]!
    expect((await value.call('/auth/crypto/sign-in', { method: 'POST', headers: { origin: 'https://evil.invalid' } })).status).toBe(403)

    const badState = await value.call('/auth/crypto/mock/callback', {
      headers: { cookie: csrf },
      query: '?state=wrong&code=mock.wrong',
    })
    expect(badState.status).toBe(400)
    const location = new URL(String(start.headers.location), 'http://localhost:3080')
    const callback = await value.call(location.pathname, { headers: { cookie: csrf }, query: location.search })
    expect(callback.status).toBe(303)
    const replay = await value.call(location.pathname, { headers: { cookie: csrf }, query: location.search })
    expect(replay.status).toBe(400)
    expect((await value.call('/auth/crypto/logout', {
      method: 'POST', headers: { origin: 'https://evil.invalid' },
    })).status).toBe(403)
  })

  it('keeps concurrent browser sessions isolated when one rotates or signs out', async () => {
    const value = await subject()
    const first = await value.signIn()
    const second = await value.signIn()
    expect(first.sessionCookie).not.toBe(second.sessionCookie)
    const firstPeer = value.authenticate({ cookie: first.sessionCookie })
    const secondPeer = value.authenticate({ cookie: second.sessionCookie })
    expect(firstPeer).not.toBe(secondPeer)

    const auth = value.ctx.get('cryptoAuth')!
    const firstStatus = JSON.parse((await value.call('/auth/crypto/status', { headers: { cookie: first.sessionCookie } })).body) as { sessionId: string }
    const secondStatus = JSON.parse((await value.call('/auth/crypto/status', { headers: { cookie: second.sessionCookie } })).body) as { sessionId: string }
    expect(firstStatus.sessionId).not.toBe(secondStatus.sessionId)
    await auth.authorize({ consumer: 'first', destination: 'https://mock-platform.invalid/v1', sessionId: firstStatus.sessionId })
    await auth.authorize({ consumer: 'second', destination: 'https://mock-platform.invalid/v1', sessionId: secondStatus.sessionId })

    await value.call('/auth/crypto/logout', {
      method: 'POST', headers: { cookie: first.sessionCookie, origin: 'http://localhost:3080' },
    })
    expect(firstPeer?.signal.aborted).toBe(true)
    expect(secondPeer?.signal.aborted).toBe(false)
    expect(value.authenticate({ cookie: second.sessionCookie })).toBe(secondPeer)
  })

  it('rotates the previous browser session on a fresh sign-in without disturbing another browser', async () => {
    const value = await subject()
    const first = await value.signIn()
    const oldPeer = value.authenticate({ cookie: first.sessionCookie })
    const start = await value.call('/auth/crypto/sign-in', {
      method: 'POST', headers: { cookie: first.sessionCookie, origin: 'http://localhost:3080' },
    })
    const csrf = String(start.headers['set-cookie']).split(';', 1)[0]!
    const location = new URL(String(start.headers.location), 'http://localhost:3080')
    const callback = await value.call(location.pathname, { headers: { cookie: csrf }, query: location.search })
    const rotated = String((callback.headers['set-cookie'] as string[])[0]).split(';', 1)[0]!
    expect(value.authenticate({ cookie: first.sessionCookie })).toBeUndefined()
    expect(oldPeer?.signal.aborted).toBe(true)
    expect(value.authenticate({ cookie: rotated })).toBeDefined()
  })
})

describe('CryptoAuth model credential flow', () => {
  it('refreshes expiry, invalidates a 401 credential, and never exposes the key in status or failures', async () => {
    let now = 1_700_000_000_000
    vi.spyOn(Date, 'now').mockImplementation(() => now)
    const refresh = vi.spyOn(MockCryptoAuthAdapter.prototype, 'refreshCredential')
    const value = await subject({
      mockApiKey: 'one-shot-secret-key',
      mockCredentialLifetimeMs: 1_000,
      credentialRefreshSkewMs: 0,
    })
    const signedIn = await value.signIn()
    const auth = value.ctx.get('cryptoAuth')!
    const initial = await auth.authorize({ consumer: 'model', destination: 'https://mock-platform.invalid/v1/messages' })
    expect(initial.credential.expiresAt).toBe(now + 1_000)

    now += 1_001
    const expiredRefresh = await auth.authorize({ consumer: 'model', destination: 'https://mock-platform.invalid/v1/messages' })
    expect(refresh).toHaveBeenCalledTimes(1)
    expect(expiredRefresh.credential.expiresAt).toBe(now + 1_000)

    await expiredRefresh.reject()
    await vi.waitFor(() => { expect(refresh).toHaveBeenCalledTimes(2) })
    const afterRejection = await auth.authorize({ consumer: 'model', destination: 'https://mock-platform.invalid/v1/messages' })
    expect(afterRejection.credential.state).toBe('ready')
    const status = await value.call('/auth/crypto/status', { headers: { cookie: signedIn.sessionCookie } })
    expect(status.body).not.toContain('one-shot-secret-key')
    expect(afterRejection.headers.authorization).toContain('one-shot-secret-key')
    await expect(auth.authorize({ consumer: 'model', destination: 'https://other.invalid/v1/messages' })).rejects.toMatchObject({
      code: 'CRYPTO_AUTH_CREDENTIAL_MISSING',
    })
  })

  it('fails quota-exhausted and expired unrefreshed credentials with distinct typed errors', async () => {
    const quota = await subject({ mockQuotaStatus: 'exhausted' })
    await quota.signIn()
    await expect(quota.ctx.get('cryptoAuth')!.authorize({
      consumer: 'model', destination: 'https://mock-platform.invalid/v1',
    })).rejects.toMatchObject({ code: 'CRYPTO_AUTH_QUOTA_EXHAUSTED' })

    let now = 1_700_000_000_000
    vi.spyOn(Date, 'now').mockImplementation(() => now)
    const expired = await subject({ mockCredentialLifetimeMs: 1_000, credentialRefreshSkewMs: 0 })
    await expired.signIn()
    now += 1_001
    vi.spyOn(MockCryptoAuthAdapter.prototype, 'refreshCredential').mockRejectedValueOnce(
      new CryptoAuthError('adapter failure containing should-not-leak', 'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED'),
    )
    const expiredFailure = await expired.ctx.get('cryptoAuth')!.authorize({
      consumer: 'model', destination: 'https://mock-platform.invalid/v1',
    }).catch((error: unknown) => error)
    expect(expiredFailure).toMatchObject({ code: 'CRYPTO_AUTH_CREDENTIAL_REFRESH_FAILED' })
    expect(String(expiredFailure)).not.toContain('should-not-leak')
    expect(String(expiredFailure)).not.toContain('mock-api-key')
  })

  it('selects only the requested Crypto user credential and keeps refresh and logout per user', async () => {
    const adapter = new TwoUserAdapter()
    const value = await subject({
      mode: 'external',
      issuer: 'https://identity.example',
      clientId: 'crypto-harness',
      redirectUri: 'http://localhost:3080/auth/crypto/callback',
      apiCredentialEndpoint: 'https://platform.example/credentials',
      adapterService: 'twoUserAuth',
    }, { adapter, adapterService: 'twoUserAuth' })
    const aliceSignIn = await value.signIn()
    const bobSignIn = await value.signIn()
    const alicePeer = value.authenticate({ cookie: aliceSignIn.sessionCookie })
    const bobPeer = value.authenticate({ cookie: bobSignIn.sessionCookie })
    const aliceId = cryptoUserId('alice')
    const bobId = cryptoUserId('bob')
    expect(alicePeer?.principal).toMatchObject({ kind: 'crypto-user', userId: aliceId, subject: 'alice' })
    expect(bobPeer?.principal).toMatchObject({ kind: 'crypto-user', userId: bobId, subject: 'bob' })
    expect(alicePeer?.principal).not.toEqual(bobPeer?.principal)

    const statusOf = async (cookie: string) => JSON.parse(
      (await value.call('/auth/crypto/status', { headers: { cookie } })).body,
    ) as { readonly sessionId: string }
    const aliceSession = await statusOf(aliceSignIn.sessionCookie)
    const bobSession = await statusOf(bobSignIn.sessionCookie)
    const auth = value.ctx.get('cryptoAuth')!

    const alice = await auth.authorize({
      consumer: 'alice-model',
      destination: 'https://platform.example/alice/v1/messages',
      userId: aliceId,
    })
    const bob = await auth.authorize({
      consumer: 'bob-model',
      destination: 'https://platform.example/bob/v1/messages',
      userId: bobId,
    })
    expect(alice.headers.authorization).toBe('Bearer key-alice')
    expect(bob.headers.authorization).toBe('Bearer key-bob')
    await expect(auth.authorize({
      consumer: 'missing-user',
      destination: 'https://platform.example/v1/messages',
    })).rejects.toMatchObject({ code: 'CRYPTO_AUTH_SESSION_AMBIGUOUS' })
    await expect(auth.authorize({
      consumer: 'wrong-user',
      destination: 'https://platform.example/bob/v1/messages',
      sessionId: aliceSession.sessionId,
      userId: bobId,
    })).rejects.toMatchObject({ code: 'CRYPTO_AUTH_SESSION_INVALID' })
    await expect(auth.authorize({
      consumer: 'unknown-user',
      destination: 'https://platform.example/v1/messages',
      userId: cryptoUserId('mallory'),
    })).rejects.toMatchObject({ code: 'CRYPTO_AUTH_SESSION_INVALID' })

    await bob.reject()
    await vi.waitFor(() => { expect(adapter.refreshed).toEqual(['bob']) })
    const aliceAfterBobRefresh = await auth.authorize({
      consumer: 'alice-model',
      destination: 'https://platform.example/alice/v1/messages',
      userId: aliceId,
    })
    const bobAfterRefresh = await auth.authorize({
      consumer: 'bob-model',
      destination: 'https://platform.example/bob/v1/messages',
      userId: bobId,
    })
    expect(aliceAfterBobRefresh.headers.authorization).toBe('Bearer key-alice')
    expect(bobAfterRefresh.headers.authorization).toBe('Bearer refreshed-1-bob')

    await value.call('/auth/crypto/logout', {
      method: 'POST',
      headers: { cookie: aliceSignIn.sessionCookie, origin: 'http://localhost:3080' },
    })
    expect(adapter.loggedOut).toEqual(['alice'])
    expect(alicePeer?.signal.aborted).toBe(true)
    expect(bobPeer?.signal.aborted).toBe(false)
    await expect(auth.authorize({
      consumer: 'bob-model',
      destination: 'https://platform.example/bob/v1/messages',
      userId: bobId,
    })).resolves.toMatchObject({ headers: { authorization: 'Bearer refreshed-1-bob' } })
    await expect(auth.authorize({
      consumer: 'alice-model',
      destination: 'https://platform.example/alice/v1/messages',
      userId: aliceId,
    })).rejects.toMatchObject({ code: 'CRYPTO_AUTH_SESSION_INVALID' })
    expect(bobSession.sessionId).toMatch(/^s_/u)
  })

  it('coalesces concurrent credential refreshes for one browser session', async () => {
    let now = 1_700_000_000_000
    vi.spyOn(Date, 'now').mockImplementation(() => now)
    const refresh = vi.spyOn(MockCryptoAuthAdapter.prototype, 'refreshCredential')
    const value = await subject({ mockCredentialLifetimeMs: 1_000, credentialRefreshSkewMs: 0 })
    await value.signIn()
    now += 1_001
    const auth = value.ctx.get('cryptoAuth')!
    const requests = Array.from({ length: 8 }, () => auth.authorize({
      consumer: 'model', destination: 'https://mock-platform.invalid/v1/messages',
    }))
    const results = await Promise.all(requests)
    expect(results).toHaveLength(8)
    expect(refresh).toHaveBeenCalledTimes(1)
  })

  it('expires an idle browser session without accepting its cookie', async () => {
    let now = 1_700_000_000_000
    vi.spyOn(Date, 'now').mockImplementation(() => now)
    const value = await subject({ sessionIdleTimeoutMs: 60_000 })
    const signedIn = await value.signIn()
    expect(value.authenticate({ cookie: signedIn.sessionCookie })).toBeDefined()
    now += 60_001
    expect(value.authenticate({ cookie: signedIn.sessionCookie })).toBeUndefined()
  })
})

describe('CryptoAuth external configuration', () => {
  it('requires complete external configuration and validates URL and secret-reference fields', () => {
    expect(() => resolveConfig({ mode: 'external' }, 'http:')).toThrow(CryptoAuthError)
    expect(() => resolveConfig({
      mode: 'external',
      issuer: 'https://id.example',
      clientId: 'client',
      redirectUri: 'javascript:alert(1)',
      apiCredentialEndpoint: 'https://api.example/credentials',
    }, 'http:')).toThrow(/redirectUri/)
    expect(() => resolveConfig({
      mode: 'external',
      issuer: 'https://id.example',
      clientId: 'client',
      clientSecretEnv: 'not a variable',
      redirectUri: 'http://localhost:3080/auth/crypto/callback',
      apiCredentialEndpoint: 'https://api.example/credentials',
    }, 'http:')).toThrow(/clientSecretEnv/)
  })

  it('fails at plugin load when external mode has no registered adapter service', async () => {
    const ctx = new Context()
    const authentication = new ConnectionAuthentication(ctx)
    ctx.provide('credentials', {})
    ctx.provide('connection', { authentication })
    ctx.provide('webServer', { protocol: 'http:', register: () => () => undefined })
    ctx.provide('webApp', { getAdvertisedUrl: () => 'http://localhost:3080' })
    const { default: CryptoAuth } = await import('../src/index.ts')
    const fiber = ctx.plugin(CryptoAuth, {
      mode: 'external',
      issuer: 'https://id.example',
      clientId: 'client',
      redirectUri: 'http://localhost:3080/auth/crypto/callback',
      apiCredentialEndpoint: 'https://api.example/credentials',
    })
    await expect(fiber.await()).rejects.toMatchObject({ code: 'CRYPTO_AUTH_EXTERNAL_ADAPTER_MISSING' })
  })
})
