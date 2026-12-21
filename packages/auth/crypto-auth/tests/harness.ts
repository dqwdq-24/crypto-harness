/** Test context with real Connection authentication and an in-memory credentials provider. */
import { EventEmitter } from 'node:events'
import type { IncomingHttpHeaders, IncomingMessage } from 'node:http'
import { Context } from '@deepseek-ai/cordis'
import { ConnectionAuthentication, type HostConnectionHandle, type PeerScope } from '@deepseek-ai/dsh-client-connection'
import {
  CredentialProvider,
  type CredentialInfo,
  type CredentialKey,
  type CredentialRecord,
  type CredentialRecordEntry,
  type CredentialRecordInfo,
  type CredentialRef,
} from '@deepseek-ai/dsh-credentials'
import type { WebRoute, WebServer } from '@deepseek-ai/dsh-host-webserver'
import CryptoAuth, { type CryptoAuthConfig } from '../src/index.ts'
import type { CryptoAuthAdapter } from '../src/types.ts'

/** In-memory implementation of the credentials seam for deterministic service tests. */
export class MemoryCredentials extends CredentialProvider {
  readonly records = new Map<CredentialKey, CredentialRecord>()

  resolve(_ref: CredentialRef): Promise<undefined> { return Promise.resolve(undefined) }
  describe(_ref: CredentialRef): Promise<CredentialInfo> { return Promise.resolve({ configured: false, writable: true }) }
  set(_ref: CredentialRef, _value: string): Promise<void> { return Promise.resolve() }
  unset(_ref: CredentialRef): Promise<void> { return Promise.resolve() }
  readRecord(key: CredentialKey): Promise<CredentialRecord | undefined> { return Promise.resolve(this.records.get(key)) }
  describeRecord(key: CredentialKey): Promise<CredentialRecordInfo> {
    const record = this.records.get(key)
    return Promise.resolve({ configured: record !== undefined, writable: true, ...record === undefined ? {} : { kind: record.kind } })
  }
  listRecords(): Promise<readonly CredentialRecordEntry[]> {
    return Promise.resolve([...this.records].map(([key, record]) => ({ key, kind: record.kind })))
  }
  async modifyRecord(
    key: CredentialKey,
    mutate: (current: CredentialRecord | undefined) => Promise<CredentialRecord | undefined>,
  ): Promise<CredentialRecord | undefined> {
    const current = this.records.get(key)
    const next = await mutate(current)
    if (next !== undefined) {
      this.records.set(key, next)
      this.notifyRecordUpdated(key)
    }
    return next ?? current
  }
  deleteRecord(key: CredentialKey): Promise<void> {
    this.records.delete(key)
    this.notifyRecordUpdated(key)
    return Promise.resolve()
  }
}

/** Captured HTTP route and response for direct browser-surface tests. */
export interface RouteCall {
  readonly status: number
  readonly headers: Readonly<Record<string, string | string[]>>
  readonly body: string
}

class FakeRequest extends EventEmitter {
  readonly socket = { destroyed: false }
  readonly headers: IncomingHttpHeaders
  readonly method: string
  readonly url: string
  constructor(method: string, url: string, headers: IncomingHttpHeaders = {}) {
    super()
    this.method = method
    this.url = url
    this.headers = { host: 'localhost:3080', ...headers }
  }
}

class FakeResponse extends EventEmitter {
  status = 0
  headers: Record<string, string | string[]> = {}
  body = ''
  destroyed = false
  writableEnded = false
  readonly ended: Promise<void>
  private readonly finish: () => void
  constructor() {
    super()
    const done = Promise.withResolvers<undefined>()
    this.ended = done.promise
    this.finish = () => { done.resolve(undefined) }
  }
  writeHead(status: number, headers: Readonly<Record<string, string | string[]>> = {}): this {
    this.status = status
    this.headers = { ...headers }
    return this
  }
  end(body?: string | Uint8Array): this {
    if (body !== undefined) this.body = typeof body === 'string' ? body : Buffer.from(body).toString('utf8')
    this.writableEnded = true
    this.finish()
    return this
  }
}

/** Mounted Crypto authentication context and its captured registrations. */
export interface MountedCryptoAuth {
  readonly ctx: Context
  readonly credentials: MemoryCredentials
  readonly routes: WebRoute[]
  readonly peers: PeerScope[]
  readonly authenticate: (headers: IncomingHttpHeaders) => PeerScope | undefined
  readonly requestRoot: (headers?: IncomingHttpHeaders) => Promise<{ readonly passed: boolean; readonly response?: RouteCall }>
  readonly call: (path: string, init?: { method?: string; headers?: IncomingHttpHeaders; query?: string }) => Promise<RouteCall>
  readonly signIn: () => Promise<{
    readonly sessionCookie: string
    readonly csrfCookie: string
    readonly start: RouteCall
    readonly callback: RouteCall
  }>
}

/** Optional external adapter installed before the plugin activates. */
export interface MountCryptoAuthOptions {
  readonly adapter?: CryptoAuthAdapter
  readonly adapterService?: string
}

/**
 * Mount the real CryptoAuth plugin over a real ConnectionAuthentication registry and captured Web routes.
 * @param config - mock authentication and timing overrides.
 * @returns helpers that drive the same HTTP handlers and synchronous Peer admission used in production.
 */
export async function mountCryptoAuth(
  config: CryptoAuthConfig = {},
  options: MountCryptoAuthOptions = {},
): Promise<MountedCryptoAuth> {
  const ctx = new Context()
  const credentials = new MemoryCredentials(ctx)
  const routes: WebRoute[] = []
  const peers: PeerScope[] = []
  const authentication = new ConnectionAuthentication(ctx)
  let sequence = 0
  const createPeer: HostConnectionHandle['createPeer'] = (options) => {
    const signal = new AbortController()
    const peer = {
      id: `peer-${++sequence}`,
      principal: options.principal,
      interactions: options.interactions ?? 'answer',
      ctx,
      signal: signal.signal,
      dispose: async () => { signal.abort() },
    } as PeerScope
    peers.push(peer)
    return peer
  }
  const connection = {
    authentication,
    createPeer,
  } as HostConnectionHandle
  ctx.provide('connection', connection)
  ctx.provide('webServer', {
    protocol: config.secureCookies === true ? 'https:' : 'http:',
    register(route: WebRoute) {
      routes.push(route)
      return () => { routes.splice(routes.indexOf(route), 1) }
    },
  } as WebServer)
  ctx.provide('webApp', { getAdvertisedUrl: () => 'http://localhost:3080' })
  if (options.adapter !== undefined) {
    ctx.provide(options.adapterService ?? config.adapterService ?? 'cryptoAuthExternal', options.adapter)
  }
  await ctx.plugin(CryptoAuth, Object.assign({ mode: 'mock' } as CryptoAuthConfig, config)).await()

  const call = async (path: string, init: { method?: string; headers?: IncomingHttpHeaders; query?: string } = {}): Promise<RouteCall> => {
    const route = routes.find(candidate => candidate.path === path && candidate.kind === 'exact')
    if (route === undefined || route.handler === undefined) throw new Error(`missing route ${path}`)
    const request = new FakeRequest(init.method ?? 'GET', path + (init.query ?? ''), init.headers)
    const response = new FakeResponse()
    await route.handler(request as IncomingMessage, response as never)
    await response.ended
    return { status: response.status, headers: response.headers, body: response.body }
  }
  const cookieOf = (value: string | string[] | undefined): string => {
    const first = Array.isArray(value) ? value[0] : value
    if (first === undefined) throw new Error('response did not set a cookie')
    return first.split(';', 1)[0]!
  }
  const signIn = async () => {
    const start = await call('/auth/crypto/sign-in', { method: 'POST', headers: { origin: 'http://localhost:3080' } })
    const csrf = cookieOf(start.headers['set-cookie'])
    const location = start.headers.location
    if (typeof location !== 'string') throw new Error('sign-in did not redirect')
    const url = new URL(location, 'http://localhost:3080')
    const callback = await call(url.pathname, { headers: { cookie: csrf }, query: url.search })
    return { sessionCookie: cookieOf(callback.headers['set-cookie']), csrfCookie: csrf, start, callback }
  }
  return {
    ctx,
    credentials,
    routes,
    peers,
    authenticate(headers) {
      const admission = authentication.authenticate({ headers })
      return 'peer' in admission ? admission.peer : undefined
    },
    async requestRoot(headers = {}) {
      const request = new FakeRequest('GET', '/', headers)
      const response = new FakeResponse()
      let passed = false
      await ctx.waterfall('webserver/request', request as IncomingMessage, response as never, async () => { passed = true })
      if (passed) return { passed }
      await response.ended
      return {
        passed,
        response: { status: response.status, headers: response.headers, body: response.body },
      }
    },
    call,
    signIn,
  }
}
