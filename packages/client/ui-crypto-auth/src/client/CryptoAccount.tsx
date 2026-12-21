/** Sidebar account summary, refresh, and local logout control. */
import { useCallback, useState } from 'react'
import {
  Button,
  IconRefreshOutlineRegular,
  IconUserOutlineRegular,
  Modal,
} from '@deepseek-ai/dsh-client-ui-primitives/client'
import type { HostObservable, InjectFace, PropsLocale, PropsRuntime } from '@deepseek-ai/dsh-client-ui-slots/client'
import type { CryptoAuthStatus } from '@deepseek-ai/dsh-crypto-auth/types'
import type { CryptoAuthKey } from './locales.ts'
import css from './CryptoAccount.module.css'

/** Browser state loaded from the authenticated Remote namespace. */
export type CryptoAuthUiState =
  | { readonly phase: 'loading' }
  | { readonly phase: 'ready'; readonly status: CryptoAuthStatus }
  | { readonly phase: 'failed' }

/** Actions and observable supplied by the Client plugin. */
export interface CryptoAuthInjected {
  readonly hooks: { readonly auth: HostObservable<CryptoAuthUiState> }
  /** @returns whether the account status was re-read successfully. */
  refresh(): Promise<boolean>
  /** @returns whether the browser session and cookie were removed successfully. */
  signOut(): Promise<boolean>
}

/** Props injected into the account footer control. */
export type CryptoAccountProps = PropsRuntime<'sidebar.footer.action'>
  & PropsLocale<'cryptoAuth'>
  & InjectFace<CryptoAuthInjected>

function quotaText(status: CryptoAuthStatus, t: (key: CryptoAuthKey) => string): string {
  const quota = status.credential?.quota
  if (quota === undefined) return t('unknown')
  const parts: string[] = [t(quota.status)]
  if (quota.remaining !== undefined) parts.push(String(quota.remaining))
  if (quota.limit !== undefined) parts.push(`/ ${String(quota.limit)}`)
  if (quota.unit !== undefined) parts.push(quota.unit)
  if (quota.detail !== undefined) parts.push(quota.detail)
  return parts.join(' · ')
}

function dateText(value: number): string {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}

/**
 * Render the signed-in account summary and explicit credential/session actions.
 * @param props - sidebar width, localized copy, observable account state, and actions.
 * @returns footer trigger and body-portaled account dialog.
 */
export function CryptoAccount({ wide, t, useAuth, refresh, signOut }: CryptoAccountProps) {
  const state = useAuth(snapshot => snapshot)
  const [open, setOpen] = useState(false)
  const [pending, setPending] = useState<'refresh' | 'signOut' | undefined>()
  const [failure, setFailure] = useState<'status' | 'refresh' | 'logout' | undefined>()
  const run = useCallback(async (kind: 'refresh' | 'signOut'): Promise<void> => {
    setPending(kind)
    setFailure(undefined)
    try {
      const succeeded = kind === 'refresh' ? await refresh() : await signOut()
      if (!succeeded) setFailure(kind === 'refresh' ? 'refresh' : 'logout')
    } catch (_actionFailed) {
      setFailure(kind === 'refresh' ? 'refresh' : 'logout')
    } finally {
      setPending(undefined)
    }
  }, [refresh, signOut])
  const status = state.phase === 'ready' ? state.status : undefined
  const label = status?.identity?.displayName ?? t('trigger')
  const openAccount = useCallback((): void => { setFailure(undefined); setOpen(true) }, [])
  const closeAccount = useCallback((): void => { setOpen(false) }, [])
  const refreshCredential = useCallback((): void => { void run('refresh') }, [run])
  const signOutSession = useCallback((): void => { void run('signOut') }, [run])
  return <div className={css.root}>
    <Button
      variant="ghost"
      size="sm"
      className={css.trigger}
      data-wide={wide}
      aria-label={t('open')}
      aria-haspopup="dialog"
      icon={<IconUserOutlineRegular size={14} />}
      onClick={openAccount}
    >
      {wide && <span className={css.triggerLabel}>{label}</span>}
    </Button>
    <Modal
      open={open}
      onClose={closeAccount}
      title={t('account')}
      closeLabel={t('close')}
      footer={<>
        <Button
          variant="outline"
          disabled={pending !== undefined || state.phase !== 'ready'}
          icon={<IconRefreshOutlineRegular size={14} />}
          onClick={refreshCredential}
        >
          {pending === 'refresh' ? t('refreshing') : t('refresh')}
        </Button>
        <Button
          variant="primary"
          disabled={pending !== undefined || state.phase !== 'ready'}
          onClick={signOutSession}
        >
          {pending === 'signOut' ? t('signingOut') : t('signOut')}
        </Button>
      </>}
    >
      {state.phase === 'loading' && <p className={css.loading}>{t('loading')}</p>}
      {(state.phase === 'failed' || failure === 'status') && <p className={css.notice} data-error="true" role="alert">{t('statusFailed')}</p>}
      {failure === 'refresh' && <p className={css.notice} data-error="true" role="alert">{t('refreshFailed')}</p>}
      {failure === 'logout' && <p className={css.notice} data-error="true" role="alert">{t('logoutFailed')}</p>}
      {status !== undefined && <div className={css.summary}>
        <div className={css.identity}>
          <span className={css.name}>{t('signedInAs').replace('{name}', status.identity?.displayName ?? '')}</span>
          <span className={css.badge}>{status.mode === 'mock' ? t('mockBadge') : t('externalBadge')}</span>
        </div>
        <dl className={css.details}>
          <div className={css.row}><dt>{t('credential')}</dt><dd>{t(status.credential?.state ?? 'missing')}</dd></div>
          <div className={css.row}><dt>{t('gateway')}</dt><dd className={css.url}>{status.credential?.baseUrl}</dd></div>
          <div className={css.row}><dt>{t('expires')}</dt><dd>{status.credential === undefined ? t('missing') : dateText(status.credential.expiresAt)}</dd></div>
          <div className={css.row}><dt>{t('quota')}</dt><dd>{quotaText(status, t)}</dd></div>
        </dl>
      </div>}
    </Modal>
  </div>
}
