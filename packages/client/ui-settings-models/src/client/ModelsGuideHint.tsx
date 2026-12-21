/**
 * Neutral configuration hint shown beside an unavailable model guide. The
 * deployment does not publish a branded help address yet.
 *
 * @module dsh-client-ui-settings-models/client/ModelsGuideLink
 */

import type { ReactNode } from 'react'
import type { en } from './locales.ts'
import styles from './ModelsSection.module.css'

/** Props of {@link ModelsGuideHint}. */
export interface ModelsGuideHintProps {
  /** Localizer for the neutral guidance text. */
  t: (key: keyof typeof en) => string
}

/**
 * Render the neutral guidance on a line of its own.
 * @param props - the localizer.
 * @returns the guidance paragraph.
 */
export function ModelsGuideHint(props: ModelsGuideHintProps): ReactNode {
  const { t } = props
  return <p className={styles['guideNote']}>{t('modelsGuide')}</p>
}
