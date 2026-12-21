/** Blank-home decorative lattice backdrop. */
import type { ReactNode } from 'react'
import type { HeroFrameOwnerProps } from '@deepseek-ai/dsh-client-ui-conversation/client'
import css from './CryptoHomeMotif.module.css'

/** Frame owner state and the wrapped Conversation scroll body. */
export type CryptoHomeMotifProps = HeroFrameOwnerProps & { children: ReactNode }

/**
 * Wrap the Conversation scroll body and paint the subtle lattice backdrop on
 * the blank home. The motif is decorative, noninteractive, and absent while a
 * Session is active.
 * @param props - the home state and wrapped content.
 * @returns a layout-neutral frame around the children.
 */
export function CryptoHomeMotif({ hero, children }: CryptoHomeMotifProps) {
  return (
    <div className={css.layer}>
      {hero && <div className={css.motif} data-crypto-home-motif="" aria-hidden="true" />}
      {children}
    </div>
  )
}
