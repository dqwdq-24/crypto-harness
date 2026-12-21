/** Crypto Harness logo-mark and sidebar-name occupants. */
import { BRAND } from '@deepseek-ai/dsh-brand-config'
import type { SidebarBrandMarkOwnerProps } from '@deepseek-ai/dsh-client-ui-sidebar/client'
import logoUrl from './assets/crypto-logo-white.jpg'
import css from './Brand.module.css'

/**
 * Render the supplied Crypto Harness ring logo cropped to its mark.
 * @param props - Host-supplied mark presentation.
 * @returns the framed logo mark.
 */
export function OfficialBrandMark({ size }: SidebarBrandMarkOwnerProps) {
  return (
    <span className={css.frame} style={{ width: size, height: size }}>
      <img className={css.mark} src={logoUrl} alt="" draggable={false} />
    </span>
  )
}

/**
 * Render the product name without its independently slotted mark, keeping the
 * interface typography.
 * @returns the Crypto Harness sidebar name.
 */
export function OfficialBrandName() {
  return <span className={css.name}>{BRAND.displayName}</span>
}
