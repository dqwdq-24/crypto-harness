/** Anonymous browser sign-in, callback, status, logout, and brand-asset routes. */
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import type { IncomingMessage, ServerResponse } from 'node:http'
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-host-webserver'
import {
  CRYPTO_AUTH_LOGIN_PATH,
  CRYPTO_AUTH_LOGOUT_PATH,
  CRYPTO_AUTH_SIGN_IN_PATH,
  CRYPTO_AUTH_STATUS_PATH,
} from './config.ts'
import { CryptoAuthError } from './errors.ts'
import {
  cryptoAuthPageCopy,
  selectCryptoAuthLocale,
  type CryptoAuthLocale,
} from './page-locales.ts'
import { renderSignInError, renderSignInPage } from './page.ts'
import type { CryptoAuth } from './index.ts'

const require = createRequire(import.meta.url)
const LOGO_ASSET = require.resolve('@deepseek-ai/dsh-client-ui-brand-official/src/client/assets/crypto-logo-white.jpg')

const HTML_HEADERS = {
  'content-type': 'text/html; charset=utf-8',
  'cache-control': 'no-store',
  'referrer-policy': 'same-origin',
  'x-content-type-options': 'nosniff',
  'content-security-policy': "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; form-action 'self' https: http:; base-uri 'none'; frame-ancestors 'none'",
} as const

function localeOf(request: IncomingMessage): CryptoAuthLocale {
  return selectCryptoAuthLocale(request.headers['accept-language'])
}

function wantsJson(request: IncomingMessage): boolean {
  return request.headers.accept?.split(',').some(value => value.trim().startsWith('application/json')) === true
}

function sendJson(response: ServerResponse, status: number, value: unknown, extra: Readonly<Record<string, string | string[]>> = {}): void {
  if (response.writableEnded || response.destroyed) return
  const body = JSON.stringify(value)
  response.writeHead(status, {
    'content-type': 'application/json; charset=utf-8',
    'cache-control': 'no-store',
    'x-content-type-options': 'nosniff',
    ...extra,
  })
  response.end(body)
}

function sendHtml(response: ServerResponse, status: number, html: string, extra: Readonly<Record<string, string | string[]>> = {}): void {
  if (response.writableEnded || response.destroyed) return
  response.writeHead(status, { ...HTML_HEADERS, ...extra })
  response.end(html)
}

function errorStatus(error: CryptoAuthError): number {
  switch (error.code) {
    case 'CRYPTO_AUTH_SIGN_IN_STATE_INVALID': return 400
    case 'CRYPTO_AUTH_SESSION_INVALID':
    case 'CRYPTO_AUTH_SESSION_EXPIRED':
    case 'CRYPTO_AUTH_SIGN_IN_FAILED': return 401
    case 'CRYPTO_AUTH_QUOTA_EXHAUSTED': return 402
    case 'CRYPTO_AUTH_SIGN_IN_UNAVAILABLE':
    case 'CRYPTO_AUTH_EXTERNAL_ADAPTER_MISSING':
    case 'CRYPTO_AUTH_EXTERNAL_NOT_CONFIGURED': return 503
    case 'CRYPTO_AUTH_ADAPTER_TIMEOUT': return 504
    default: return 502
  }
}

function safeFailure(error: unknown): CryptoAuthError {
  if (error instanceof CryptoAuthError) return error
  return new CryptoAuthError(
    'Crypto authentication could not complete this request. Try again or check the server log.',
    'CRYPTO_AUTH_SIGN_IN_FAILED',
  )
}

function localizedFailure(locale: CryptoAuthLocale, error: CryptoAuthError): string {
  const copy = cryptoAuthPageCopy[locale]
  switch (error.code) {
    case 'CRYPTO_AUTH_SIGN_IN_STATE_INVALID': return copy.invalid
    default: return copy.failed
  }
}

function sameOrigin(request: IncomingMessage, ctx: Context): boolean {
  const expected = new URL(ctx.webApp.getAdvertisedUrl()).origin
  const origin = request.headers.origin
  if (origin !== undefined && origin !== expected) return false
  return request.headers['sec-fetch-site'] !== 'cross-site'
}

function requestLifetime(request: IncomingMessage, response: ServerResponse): {
  readonly signal: AbortSignal
  readonly close: () => void
} {
  const controller = new AbortController()
  const abort = (): void => { controller.abort() }
  request.once('aborted', abort)
  response.once('close', abort)
  return {
    signal: controller.signal,
    close() {
      request.off('aborted', abort)
      response.off('close', abort)
    },
  }
}

function callbackParameters(url: URL): Readonly<Record<string, string>> | undefined {
  const result: Record<string, string> = {}
  let count = 0
  for (const [name, value] of url.searchParams) {
    if (++count > 32 || name.length === 0 || name.length > 128 || value.length > 8_192
      || Object.hasOwn(result, name)) return undefined
    result[name] = value
  }
  return result
}

function registerExact(
  ctx: Context,
  path: string,
  methods: readonly string[],
  run: (request: IncomingMessage, response: ServerResponse, url: URL) => void | Promise<void>,
  label: string,
): void {
  ctx.effect(() => ctx.webServer.register({
    kind: 'exact',
    path,
    auth: 'anonymous',
    handler: (request, response) => {
      if (!methods.includes(request.method ?? 'GET')) {
        response.writeHead(405, { allow: methods.join(', '), 'cache-control': 'no-store' })
        response.end()
        return
      }
      const url = new URL(request.url ?? '/', 'http://crypto-auth.invalid')
      void Promise.resolve().then(() => run(request, response, url)).catch((_routeFailed: unknown) => {
        if (!response.writableEnded && !response.destroyed) {
          response.writeHead(500, { 'cache-control': 'no-store' })
          response.end()
        }
      })
    },
  }), `crypto-auth: ${label}`)
}

/**
 * Register the anonymous browser routes for one active interactive authentication service.
 * @param ctx - Host Web server context.
 * @param auth - initialized Crypto authentication service.
 */
export function registerCryptoAuthRoutes(ctx: Context, auth: CryptoAuth): void {
  const loginPath = auth.loginPath()
  const signInPage = (request: IncomingMessage, response: ServerResponse): void => {
    const locale = localeOf(request)
    sendHtml(response, 200, renderSignInPage(locale, auth.mode === 'mock' ? 'mock' : 'external'))
  }
  registerExact(ctx, CRYPTO_AUTH_LOGIN_PATH, ['GET', 'HEAD'], (request, response) => {
    if (request.method === 'HEAD') {
      response.writeHead(200, HTML_HEADERS)
      response.end()
      return
    }
    signInPage(request, response)
  }, 'sign-in page')

  registerExact(ctx, CRYPTO_AUTH_SIGN_IN_PATH, ['POST'], async (request, response) => {
    const locale = localeOf(request)
    if (!sameOrigin(request, ctx)) {
      sendHtml(response, 403, renderSignInError(locale, cryptoAuthPageCopy[locale].failed, loginPath))
      return
    }
    const lifetime = requestLifetime(request, response)
    try {
      const result = await auth.startSignIn(request.headers, lifetime.signal)
      response.writeHead(303, {
        location: result.action.redirectUrl,
        'set-cookie': result.csrfCookie,
        'cache-control': 'no-store',
        'referrer-policy': 'no-referrer',
      })
      response.end()
    } catch (cause) {
      const error = safeFailure(cause)
      if (wantsJson(request)) sendJson(response, errorStatus(error), { ok: false, error: { code: error.code, message: error.message } })
      else sendHtml(response, errorStatus(error), renderSignInError(locale, localizedFailure(locale, error), loginPath))
    } finally {
      lifetime.close()
    }
  }, 'sign-in start')

  for (const path of auth.callbackPaths()) {
    registerExact(ctx, path, ['GET'], async (request, response, url) => {
      const locale = localeOf(request)
      const parameters = callbackParameters(url)
      if (parameters === undefined) {
        sendHtml(response, 400, renderSignInError(locale, cryptoAuthPageCopy[locale].invalid, loginPath))
        return
      }
      const lifetime = requestLifetime(request, response)
      try {
        const result = await auth.completeSignIn(request.headers, parameters, lifetime.signal)
        response.writeHead(303, {
          location: '/',
          'set-cookie': [result.sessionCookie, result.clearSignInCookie],
          'cache-control': 'no-store',
          'referrer-policy': 'no-referrer',
        })
        response.end()
      } catch (cause) {
        const error = safeFailure(cause)
        sendHtml(response, errorStatus(error), renderSignInError(locale, localizedFailure(locale, error), loginPath))
      } finally {
        lifetime.close()
      }
    }, 'provider callback')
  }

  registerExact(ctx, CRYPTO_AUTH_STATUS_PATH, ['GET', 'HEAD'], (request, response) => {
    const value = auth.publicStatus(request.headers)
    if (request.method === 'HEAD') {
      response.writeHead(200, { 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' })
      response.end()
      return
    }
    sendJson(response, 200, value)
  }, 'public status')

  registerExact(ctx, CRYPTO_AUTH_LOGOUT_PATH, ['POST'], async (request, response) => {
    if (!sameOrigin(request, ctx)) {
      sendJson(response, 403, {
        ok: false,
        error: { code: 'CRYPTO_AUTH_LOGOUT_FAILED', message: 'Cross-site logout requests are refused.' },
      })
      return
    }
    const lifetime = requestLifetime(request, response)
    try {
      const result = await auth.logout(request.headers, lifetime.signal)
      sendJson(response, 200, { ok: true, providerRevoked: result.providerRevoked }, {
        'set-cookie': result.clearSessionCookie,
      })
    } catch (cause) {
      const error = safeFailure(cause)
      sendJson(response, errorStatus(error), {
        ok: false,
        error: { code: error.code, message: error.message },
      }, { 'set-cookie': auth.clearSessionCookie() })
    } finally {
      lifetime.close()
    }
  }, 'browser logout')

  registerExact(ctx, '/auth/crypto/assets/logo.jpg', ['GET', 'HEAD'], async (request, response) => {
    const bytes = await readFile(LOGO_ASSET)
    response.writeHead(200, {
      'content-type': 'image/jpeg',
      'cache-control': 'public, max-age=31536000, immutable',
      'x-content-type-options': 'nosniff',
    })
    response.end(request.method === 'HEAD' ? undefined : bytes)
  }, 'logo asset')
}
