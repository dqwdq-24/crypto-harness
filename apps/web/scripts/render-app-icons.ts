/**
 * Publish the reviewed Crypto Harness derivatives from `assets/brand/` to the
 * Web application's `public/` directory. The canonical images are produced
 * and digest-verified by `scripts/derive-brand-assets.py`; this script copies
 * them byte-for-byte and wraps the 48px favicon in self-contained SVG files
 * so browser theme links retain the logo artwork without external requests.
 * @module render-app-icons
 */

import { copyFile, readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Canonical derived PNG directory verified by `derive-brand-assets.py --check`. */
export const DERIVED_BRAND_DIRECTORY = fileURLToPath(new URL('../../../assets/brand/', import.meta.url))

/** Directory to which the Web application publishes icons and favicons. */
export const ICON_OUTPUT_DIRECTORY = fileURLToPath(new URL('../public/', import.meta.url))

/** One canonical icon copied into the Web public directory. */
export interface AppIconVariant {
  /** File name inside both `assets/brand/` and `apps/web/public/`. */
  readonly file: string
  /** Square edge in pixels. */
  readonly size: number
  /** Installation role consumed by the Web manifest or Safari. */
  readonly kind: 'any' | 'maskable' | 'apple'
}

/** Install icons declared by the Web manifest and the linked Apple icon. */
export const APP_ICON_VARIANTS: readonly AppIconVariant[] = Object.freeze([
  { file: 'icon-192.png', size: 192, kind: 'any' },
  { file: 'icon-512.png', size: 512, kind: 'any' },
  { file: 'icon-maskable-512.png', size: 512, kind: 'maskable' },
  { file: 'apple-touch-icon.png', size: 180, kind: 'apple' },
])

/** Plain browser favicon sizes copied alongside the SVG wrappers. */
export const FAVICON_VARIANTS: readonly AppIconVariant[] = Object.freeze([
  { file: 'favicon-32.png', size: 32, kind: 'any' },
  { file: 'favicon-48.png', size: 48, kind: 'any' },
])

/** Wrap one canonical PNG in a self-contained SVG favicon. */
export function faviconSvg(png: Uint8Array): string {
  const encoded = Buffer.from(png).toString('base64')
  return '<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48">'
    + `<image width="48" height="48" href="data:image/png;base64,${encoded}"/>`
    + '</svg>\n'
}

/** Read all canonical Web icon bytes without modifying the source assets. */
export async function renderAppIcons(): Promise<readonly { variant: AppIconVariant; png: Buffer }[]> {
  return Promise.all([...APP_ICON_VARIANTS, ...FAVICON_VARIANTS].map(async variant => ({
    variant,
    png: await readFile(join(DERIVED_BRAND_DIRECTORY, variant.file)),
  })))
}

async function main(): Promise<void> {
  const icons = await renderAppIcons()
  await Promise.all(icons.map(({ variant }) => copyFile(
    join(DERIVED_BRAND_DIRECTORY, variant.file),
    join(ICON_OUTPUT_DIRECTORY, variant.file),
  )))
  const favicon = faviconSvg(await readFile(join(DERIVED_BRAND_DIRECTORY, 'favicon-48.png')))
  await Promise.all(['favicon.svg', 'favicon-dark.svg'].map(file => writeFile(join(ICON_OUTPUT_DIRECTORY, file), favicon)))
  console.info(`app icons: published ${icons.map(({ variant }) => variant.file).join(', ')} and SVG favicon wrappers`)
}

if (process.argv[1] !== undefined && import.meta.filename === fileURLToPath(new URL(`file://${process.argv[1]}`))) {
  await main()
}
