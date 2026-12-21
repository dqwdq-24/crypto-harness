/** Crypto-branded anonymous sign-in and callback documents. */
import { BRAND } from '@deepseek-ai/dsh-brand-config'
import {
  cryptoAuthPageCopy,
  type CryptoAuthLocale,
  type CryptoAuthPageCopy,
} from './page-locales.ts'

function escapeHtml(value: string): string {
  return value.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;')
}

function pageDocument(locale: CryptoAuthLocale, copy: CryptoAuthPageCopy, content: string): string {
  const p = BRAND.palette
  return `<!doctype html>
<html lang="${locale}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="same-origin"><meta name="robots" content="noindex"><title>${escapeHtml(copy.title)}</title>
<style>
:root{color-scheme:light dark;font-family:var(--dsh-font-family,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif);background:${p.lightBackground};color:${p.darkBackground}}
@media(prefers-color-scheme:dark){:root{background:${p.darkBackground};color:${p.lightBackground}}}
*{box-sizing:border-box}body{margin:0;min-height:100dvh}.page{min-height:100dvh;display:grid;place-items:center;padding:24px 16px}
.card{width:100%;max-width:420px;padding:32px 24px;border:1px solid color-mix(in srgb,currentColor 16%,transparent);border-radius:16px;background:color-mix(in srgb,currentColor 3%,transparent)}
.brand-frame{width:84px;height:84px;margin:0 auto 20px;border-radius:18px;overflow:hidden;background:#fefefe}.brand{display:block;width:205%;height:205%;max-width:none;margin:-52.5% 0 0 -52.5%;object-fit:cover}
h1{margin:0 0 12px;font-size:22px;line-height:1.3;font-weight:500;text-align:center}p{margin:0 0 24px;font-size:14px;line-height:1.55;color:color-mix(in srgb,currentColor 74%,transparent);text-align:center}
button,a.button{display:block;width:100%;min-height:44px;padding:10px 16px;border:0;border-radius:10px;background:${p.primaryBlue};color:${p.darkBackground};font:inherit;font-size:14px;font-weight:500;text-align:center;text-decoration:none;cursor:pointer}
button:focus-visible,a.button:focus-visible{outline:2px solid currentColor;outline-offset:3px}form{margin:0}
</style></head><body><main class="page"><section class="card"><div class="brand-frame"><img class="brand" src="./assets/logo.jpg" alt="${escapeHtml(BRAND.displayName)}"></div>${content}</section></main></body></html>`
}

/**
 * Render the anonymous Crypto Harness sign-in document.
 * @param locale - selected page language.
 * @param mode - configured mock or external mode.
 * @returns complete self-contained HTML.
 */
export function renderSignInPage(locale: CryptoAuthLocale, mode: 'mock' | 'external'): string {
  const copy = cryptoAuthPageCopy[locale]
  const description = mode === 'mock' ? copy.mockDescription : copy.description
  return pageDocument(locale, copy,
    `<h1>${escapeHtml(copy.title)}</h1><p>${escapeHtml(description)}</p>`
    + `<form method="post" action="./sign-in"><button type="submit">${escapeHtml(copy.action)}</button></form>`)
}

/**
 * Render a visible callback failure with a same-origin retry action.
 * @param locale - selected page language.
 * @param message - localized safe explanation.
 * @param retryHref - public sign-in page path, including any advertised proxy prefix.
 * @returns complete self-contained HTML.
 */
export function renderSignInError(locale: CryptoAuthLocale, message: string, retryHref: string): string {
  const copy = cryptoAuthPageCopy[locale]
  return pageDocument(locale, copy,
    `<h1>${escapeHtml(copy.title)}</h1><p role="alert">${escapeHtml(message)}</p>`
    + `<a class="button" href="${escapeHtml(retryHref)}">${escapeHtml(copy.retry)}</a>`)
}
