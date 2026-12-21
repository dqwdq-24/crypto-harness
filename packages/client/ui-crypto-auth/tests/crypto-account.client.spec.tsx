// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from 'vitest'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { Context } from '@deepseek-ai/cordis'
import { CRYPTO_AUTH_CONFIG_GLOBAL, type CryptoAuthStatus, type CryptoCredentialSummary } from '@deepseek-ai/dsh-crypto-auth/types'
import { CryptoAccount, type CryptoAccountProps } from '../src/client/CryptoAccount.tsx'
import { apply } from '../src/client/index.ts'
import { en } from '../src/client/locales.ts'

const contexts: Context[] = []
afterEach(async () => {
  cleanup()
  vi.restoreAllMocks()
  Reflect.deleteProperty(globalThis, CRYPTO_AUTH_CONFIG_GLOBAL)
  for (const ctx of contexts.splice(0)) await ctx.fiber.dispose()
})

const credential: CryptoCredentialSummary = {
  baseUrl: 'https://gateway.example/v1',
  expiresAt: Date.UTC(2030, 0, 2, 3, 4, 5),
  state: 'ready',
  quota: { status: 'low', remaining: 3, limit: 10, unit: 'tokens', detail: 'mock quota' },
}

const status: CryptoAuthStatus = {
  mode: 'mock',
  authenticated: true,
  sessionId: 's_1234567890abcdef',
  identity: { subject: 'mock-user', displayName: 'Ada Lovelace' },
  credential,
  expiresAt: Date.UTC(2030, 0, 3),
}

function injected(initial: CryptoAuthStatus = status) {
  let snapshot = { phase: 'ready' as const, status: initial }
  const listeners = new Set<() => void>()
  const observable = {
    getSnapshot: () => snapshot,
    subscribe(listener: () => void) {
      listeners.add(listener)
      return () => { listeners.delete(listener) }
    },
  }
  const useAuth = <T,>(selector: (value: typeof snapshot) => T): T => selector(snapshot)
  const refresh = vi.fn(async () => {
    snapshot = { phase: 'ready', status: initial }
    for (const listener of listeners) listener()
    return true
  })
  const signOut = vi.fn(async () => true)
  return { observable, useAuth, refresh, signOut }
}

describe('CryptoAccount', () => {
  it('shows non-secret identity, gateway, expiry, and quota and never renders an API key', async () => {
    const credentialWithRejectedExtra = {
      ...credential,
      apiKey: 'must-never-render-this',
    }
    const actions = injected({
      mode: status.mode,
      authenticated: status.authenticated,
      ...status.sessionId === undefined ? {} : { sessionId: status.sessionId },
      ...status.identity === undefined ? {} : { identity: status.identity },
      ...status.expiresAt === undefined ? {} : { expiresAt: status.expiresAt },
      credential: credentialWithRejectedExtra,
    })
    const props = {
      wide: true,
      t: (key: keyof typeof en) => en[key],
      useAuth: actions.useAuth,
      refresh: actions.refresh,
      signOut: actions.signOut,
    } as CryptoAccountProps
    render(<CryptoAccount {...props} />)
    fireEvent.click(screen.getByRole('button', { name: en.open }))
    expect(screen.getByText('Signed in as Ada Lovelace')).toBeTruthy()
    expect(screen.getByText('https://gateway.example/v1')).toBeTruthy()
    expect(screen.getByText(/3 · \/ 10 · tokens · mock quota/)).toBeTruthy()
    expect(document.body.textContent).not.toContain(credentialWithRejectedExtra.apiKey)
    expect(document.body.textContent).not.toContain(credential.baseUrl + '?key')

    fireEvent.click(screen.getByRole('button', { name: en.refresh }))
    await waitFor(() => { expect(actions.refresh).toHaveBeenCalledOnce() })
    fireEvent.click(screen.getByRole('button', { name: en.signOut }))
    await waitFor(() => { expect(actions.signOut).toHaveBeenCalledOnce() })
  })

  it('keeps failed refresh and logout actions visible without replacing the account details', async () => {
    const actions = injected()
    actions.refresh.mockRejectedValueOnce(new Error('private failure'))
    const props = {
      wide: true,
      t: (key: keyof typeof en) => en[key],
      useAuth: actions.useAuth,
      refresh: actions.refresh,
      signOut: actions.signOut,
    } as CryptoAccountProps
    render(<CryptoAccount {...props} />)
    fireEvent.click(screen.getByRole('button', { name: en.open }))
    fireEvent.click(screen.getByRole('button', { name: en.refresh }))
    expect(await screen.findByText(en.refreshFailed)).toBeTruthy()
    expect(screen.getByText('Signed in as Ada Lovelace')).toBeTruthy()
    expect(document.body.textContent).not.toContain('private failure')
  })
})

describe('Crypto authentication client registration', () => {
  it('does nothing in local mode so launch-token Web behavior keeps its existing controls', () => {
    Reflect.set(globalThis, CRYPTO_AUTH_CONFIG_GLOBAL, {
      mode: 'local', loginPath: '/auth/crypto/login', statusPath: '/auth/crypto/status', logoutPath: '/auth/crypto/logout',
    })
    const registerLocale = vi.fn()
    const injectSlot = vi.fn()
    const ctx = new Context()
    contexts.push(ctx)
    ctx.provide('locale', { register: registerLocale } as never)
    ctx.provide('slots', { inject: injectSlot } as never)
    ctx.provide('remote', { cryptoAuth: { status: vi.fn(), refresh: vi.fn() } } as never)
    apply(ctx)
    expect(registerLocale).not.toHaveBeenCalled()
    expect(injectSlot).not.toHaveBeenCalled()
  })

  it('reads status through the generated Remote namespace and registers the footer control in mock mode', async () => {
    Reflect.set(globalThis, CRYPTO_AUTH_CONFIG_GLOBAL, {
      mode: 'mock', loginPath: '/auth/crypto/login', statusPath: '/auth/crypto/status', logoutPath: '/auth/crypto/logout',
    })
    const dispose = () => {}
    const registerLocale = vi.fn<(namespace: string, dictionaries: Record<string, unknown>) => () => void>(() => dispose)
    const register = vi.fn(() => dispose)
    const statusCall = vi.fn(async () => ({ ok: true as const, value: status }))
    const refresh = vi.fn(async () => ({ ok: true as const, value: status }))
    const injectSlot = vi.fn((_name: string, callback: () => unknown) => callback())
    const ctx = new Context()
    contexts.push(ctx)
    ctx.provide('locale', { register: registerLocale } as never)
    ctx.provide('slots', { inject: injectSlot, register } as never)
    ctx.provide('remote', { cryptoAuth: { status: statusCall, refresh } } as never)
    apply(ctx)
    await waitFor(() => { expect(statusCall).toHaveBeenCalledOnce() })
    expect(registerLocale.mock.calls[0]?.[0]).toBe('cryptoAuth')
    expect(Object.keys(registerLocale.mock.calls[0]?.[1] ?? {}).sort()).toEqual(['de', 'en', 'es', 'fr', 'ja', 'pt', 'ru', 'zh'])
    expect(register).toHaveBeenCalledWith(expect.objectContaining({
      name: 'sidebar.footer.action', id: 'crypto-auth-account', locale: 'cryptoAuth',
    }), CryptoAccount)
  })
})
