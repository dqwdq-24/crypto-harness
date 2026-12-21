/** Client registration for Crypto authentication status, refresh, and logout. */
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-api-remotes/client'
import type {} from '@deepseek-ai/dsh-client-locale/client'
import { createSnapshotStore } from '@deepseek-ai/dsh-client-store'
import type {} from '@deepseek-ai/dsh-client-ui-renderer/client'
import type {} from '@deepseek-ai/dsh-client-ui-sidebar/client'
import type { CryptoAuthClientConfig } from '@deepseek-ai/dsh-crypto-auth/types'
import { CryptoAccount, type CryptoAuthInjected, type CryptoAuthUiState } from './CryptoAccount.tsx'
import { de, en, es, fr, ja, pt, ru, zh, type CryptoAuthKey } from './locales.ts'

export type { CryptoAccountProps, CryptoAuthInjected, CryptoAuthUiState } from './CryptoAccount.tsx'
export type { CryptoAuthKey } from './locales.ts'

const CRYPTO_AUTH_CONFIG_GLOBAL = 'CRYPTO_HARNESS_AUTH_CONFIG'

declare module '@deepseek-ai/dsh-client-ui-slots/client' {
  interface LocaleNamespaceMap { cryptoAuth: CryptoAuthKey }
}

/** Services required for the authenticated account summary. */
export const inject = ['slots', 'locale', 'remote', 'remote.cryptoAuth']

/**
 * Register Crypto authentication controls when the Host selected mock or external mode.
 * @param ctx - Client plugin scope.
 */
export function apply(ctx: Context): void {
  const page = globalThis as typeof globalThis & { readonly [key: string]: unknown }
  const config = page[CRYPTO_AUTH_CONFIG_GLOBAL] as CryptoAuthClientConfig | undefined
  if (config === undefined || config.mode === 'local') return
  ctx.effect(() => ctx.locale.register('cryptoAuth', { en, zh, ja, es, fr, de, ru, pt }), 'crypto-auth: dictionaries')
  const store = createSnapshotStore<CryptoAuthUiState>({ phase: 'loading' }, { flush: 'sync' })
  const lifetime = new AbortController()
  ctx.effect(() => () => { lifetime.abort() }, 'crypto-auth: UI requests')
  const read = async (): Promise<void> => {
    const result = await ctx.remote.cryptoAuth.status()
    if (lifetime.signal.aborted) return
    store.set(result.ok ? { phase: 'ready', status: result.value } : { phase: 'failed' })
  }
  const refresh = async (): Promise<boolean> => {
    const result = await ctx.remote.cryptoAuth.refresh(lifetime.signal)
    if (lifetime.signal.aborted) return false
    if (!result.ok) {
      store.set({ phase: 'failed' })
      return false
    }
    store.set({ phase: 'ready', status: result.value })
    return true
  }
  const signOut = async (): Promise<boolean> => {
    const response = await fetch(config.logoutPath, {
      method: 'POST',
      credentials: 'same-origin',
      cache: 'no-store',
      headers: { accept: 'application/json' },
      signal: lifetime.signal,
    })
    if (!response.ok) return false
    window.location.replace('/')
    return true
  }
  void read().catch(() => { if (!lifetime.signal.aborted) store.set({ phase: 'failed' }) })
  const injected: CryptoAuthInjected = {
    hooks: { auth: store },
    refresh,
    signOut,
  }
  ctx.slots.inject('sidebar.footer.action', () => ctx.slots.register({
    name: 'sidebar.footer.action',
    id: 'crypto-auth-account',
    locale: 'cryptoAuth',
    inject: () => injected,
  }, CryptoAccount))
}
