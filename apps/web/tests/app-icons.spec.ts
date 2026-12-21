/** Web icons are byte-identical derivatives of the reviewed Crypto Harness brand assets. */
import { readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import {
  APP_ICON_VARIANTS, DERIVED_BRAND_DIRECTORY, FAVICON_VARIANTS, ICON_OUTPUT_DIRECTORY,
  faviconSvg, renderAppIcons,
} from '../scripts/render-app-icons.ts'
import { pngSize } from './png-size.ts'

describe('Web brand icons', () => {
  it('publishes every canonical icon without resampling or recoloring', async () => {
    const generated = await renderAppIcons()
    expect(generated.map(({ variant }) => variant.file)).toEqual(
      [...APP_ICON_VARIANTS, ...FAVICON_VARIANTS].map(variant => variant.file),
    )
    for (const { variant, png } of generated) {
      expect(pngSize(png), variant.file).toEqual([variant.size, variant.size])
      expect(await readFile(join(DERIVED_BRAND_DIRECTORY, variant.file)), variant.file).toEqual(png)
      expect(await readFile(join(ICON_OUTPUT_DIRECTORY, variant.file)), variant.file).toEqual(png)
    }
  })

  it('wraps the favicon as a self-contained SVG for both browser schemes', async () => {
    const png = await readFile(join(DERIVED_BRAND_DIRECTORY, 'favicon-48.png'))
    const expected = faviconSvg(png)
    expect(expected).toContain(`data:image/png;base64,${png.toString('base64')}`)
    expect(expected).not.toContain('href="http')
    expect(await readFile(join(ICON_OUTPUT_DIRECTORY, 'favicon.svg'), 'utf8')).toBe(expected)
    expect(await readFile(join(ICON_OUTPUT_DIRECTORY, 'favicon-dark.svg'), 'utf8')).toBe(expected)
  })
})
