/** Signed browser sessions backed by the shared credentials store. */
import { createHash, createHmac, randomBytes, timingSafeEqual } from 'node:crypto'
import type { IncomingHttpHeaders } from 'node:http'
import { z } from 'zod'
import type { Context } from '@deepseek-ai/cordis'
import { credentialKey, type CredentialRecord } from '@deepseek-ai/dsh-credentials'
import { CryptoAuthError } from './errors.ts'
import type {
  CryptoIdentity,
  CryptoPlatformCredential,
  CryptoQuotaSummary,
  CryptoSessionClaims,
} from './types.ts'

/** Cookie carrying the signed Harness session token. */
export const SESSION_COOKIE = 'crypto-auth-session'
/** Short-lived cookie binding one sign-in callback to the browser that started it. */
export const SIGN_IN_COOKIE = 'crypto-auth-signin'

const SESSION_SIGNING_KEY = credentialKey('crypto-auth', 'session-signing-key')
const SESSION_JOURNAL_KEY = credentialKey('crypto-auth', 'sessions')
const SECRET_BYTES = 32
const TOKEN_BYTES = 32
const BASE64URL = /^[A-Za-z0-9_-]+$/u
const TOKEN_HASH = /^[A-Za-z0-9_-]{43}$/u
const SESSION_ID = /^s_[A-Za-z0-9_-]{16}$/u
const DAY_MS = 24 * 60 * 60 * 1000

/** Header representations accepted from Connection, Fetch, and Node HTTP callers. */
export type CryptoAuthHeaders = IncomingHttpHeaders | Headers
  | Readonly<Record<string, string | readonly string[] | undefined>>

const quotaSchema = z.object({
  status: z.enum(['available', 'low', 'exhausted', 'unknown']),
  remaining: z.number().nonnegative().optional(),
  limit: z.number().nonnegative().optional(),
  unit: z.string().min(1).optional(),
  detail: z.string().min(1).optional(),
}).strict()

const claimsSchema = z.record(z.string(), z.union([z.string(), z.number(), z.boolean(), z.null()]))

const credentialSchema = z.object({
  baseUrl: z.string(),
  apiKey: z.string().min(1),
  expiresAt: z.number().int().positive(),
  apiKeyHeader: z.enum(['authorization', 'x-api-key']),
  quota: quotaSchema,
  revision: z.string().min(1).optional(),
  rejectedAt: z.number().int().positive().optional(),
}).strict()

const sessionSchema = z.object({
  sessionId: z.string().regex(SESSION_ID),
  identity: z.object({ subject: z.string().min(1), displayName: z.string().min(1) }).strict(),
  claims: claimsSchema,
  credential: credentialSchema,
  createdAt: z.number().int().positive(),
  expiresAt: z.number().int().positive(),
}).strict()

const journalSchema = z.object({
  version: z.literal(1),
  sessions: z.record(z.string().regex(TOKEN_HASH), sessionSchema),
}).strict()

const signingKeySchema = z.object({
  version: z.literal(1),
  secret: z.string().min(1),
}).strict()

/** Persisted model credential, including its Host-only API key. */
export type StoredCredential = z.infer<typeof credentialSchema>
/** Persisted browser session, including Host-only adapter claims and model credential. */
export type StoredSession = z.infer<typeof sessionSchema>
type Journal = z.infer<typeof journalSchema>

/** Host-only session facts shared by admission, Remote status, and model authorization. */
export interface CryptoSession {
  /** Browser cookie-derived lookup key; never sent outside the Host. */
  readonly tokenHash: string
  /** Persisted session details, including the secret model API key. */
  readonly stored: StoredSession
  /** Last in-process admission time for the idle timeout. */
  lastSeenAt: number
}

interface PendingSignIn {
  readonly transactionId: string
  readonly state: string
  readonly nonce: string
  readonly redirectUri: string
  readonly cookiePath: string
  readonly expiresAt: number
  readonly replaceTokenHash?: string
}

/** One consumed pending transaction for the provider callback. */
export interface PendingCompletion {
  readonly nonce: string
  readonly state: string
  readonly redirectUri: string
  readonly cookiePath: string
  readonly replaceTokenHash?: string
}

function header(headers: CryptoAuthHeaders, name: string): string | undefined {
  if (headers instanceof Headers) return headers.get(name) ?? undefined
  const value = (headers as Record<string, string | readonly string[] | undefined>)[name.toLowerCase()]
  return typeof value === 'string' ? value : undefined
}

function cookiePairs(value: string | undefined): Map<string, string> {
  const pairs = new Map<string, string>()
  if (value === undefined) return pairs
  for (const segment of value.split(';')) {
    const at = segment.indexOf('=')
    if (at <= 0) continue
    const name = segment.slice(0, at).trim()
    if (!pairs.has(name)) pairs.set(name, segment.slice(at + 1).trim())
  }
  return pairs
}

function tokenHash(token: string): string {
  return createHash('sha256').update(token).digest('base64url')
}

function safeEqual(left: Buffer, right: Buffer): boolean {
  return left.byteLength === right.byteLength && timingSafeEqual(left, right)
}

function cookieAttributes(path: string, maxAgeSeconds: number, secure: boolean, sameSite: 'Strict' | 'Lax'): string {
  const expires = new Date(Date.now() + maxAgeSeconds * 1000).toUTCString()
  return `Path=${path}; Max-Age=${maxAgeSeconds}; Expires=${expires}; HttpOnly; SameSite=${sameSite}${secure ? '; Secure' : ''}`
}

function normalizeCredential(input: CryptoPlatformCredential): StoredCredential {
  let base: URL
  try { base = new URL(input.baseUrl) }
  catch (cause) {
    throw new CryptoAuthError(
      'The API management adapter returned an invalid model gateway URL.',
      'CRYPTO_AUTH_CREDENTIAL_MISSING', { cause },
    )
  }
  if ((base.protocol !== 'http:' && base.protocol !== 'https:') || base.username.length > 0 || base.password.length > 0
    || base.search.length > 0 || base.hash.length > 0) {
    throw new CryptoAuthError(
      'The API management adapter returned a model gateway URL that is not a plain HTTP(S) base URL.',
      'CRYPTO_AUTH_CREDENTIAL_MISSING',
    )
  }
  if (input.apiKey.length === 0 || /[\u0000-\u001f\u007f]/u.test(input.apiKey)) {
    throw new CryptoAuthError(
      'The API management adapter returned an unusable model API key. Reconnect the platform credential.',
      'CRYPTO_AUTH_CREDENTIAL_MISSING',
    )
  }
  if (!Number.isSafeInteger(input.expiresAt) || input.expiresAt <= 0) {
    throw new CryptoAuthError(
      'The API management adapter returned an invalid credential expiry.',
      'CRYPTO_AUTH_CREDENTIAL_MISSING',
    )
  }
  const quota: CryptoQuotaSummary = {
    status: input.quota.status,
    ...input.quota.remaining === undefined ? {} : { remaining: input.quota.remaining },
    ...input.quota.limit === undefined ? {} : { limit: input.quota.limit },
    ...input.quota.unit === undefined ? {} : { unit: input.quota.unit },
    ...input.quota.detail === undefined ? {} : { detail: input.quota.detail },
  }
  return {
    baseUrl: base.href.replace(/\/$/u, ''),
    apiKey: input.apiKey,
    expiresAt: input.expiresAt,
    apiKeyHeader: input.apiKeyHeader ?? 'authorization',
    quota,
    ...input.revision === undefined ? {} : { revision: input.revision },
  }
}

/**
 * Read and write signed session records through `ctx.credentials`, while keeping synchronous admission data in memory.
 * The journal and signing key are separate grant records so signing-key rotation does not rewrite sessions.
 */
export class CryptoSessionStore {
  private readonly key: Buffer
  private readonly sessions = new Map<string, CryptoSession>()
  private readonly signIns = new Map<string, PendingSignIn>()
  private readonly revocations = new Map<string, AbortController>()
  private closed = false
  private synchronizing: Promise<void> | undefined

  private constructor(
    private readonly ctx: Context,
    key: Buffer,
    private readonly lifetimeMs: number,
    private readonly idleTimeoutMs: number,
    private readonly secure: boolean,
    private readonly signInTtlMs: number,
  ) {
    this.key = key
  }

  /**
   * Load or create the signing key and restore persisted sessions.
   * @param ctx - Host providing the shared credentials store.
   * @param options - validated session, idle, cookie, and sign-in lifetimes.
   * @returns an initialized store whose removals are registered with the plugin lifetime.
   */
  static async create(ctx: Context, options: {
    readonly lifetimeMs: number
    readonly idleTimeoutMs: number
    readonly secure: boolean
    readonly signInTtlMs: number
  }): Promise<CryptoSessionStore> {
    const key = await loadSigningKey(ctx)
    const store = new CryptoSessionStore(ctx, key, options.lifetimeMs, options.idleTimeoutMs, options.secure, options.signInTtlMs)
    await store.synchronize()
    const stop = ctx.on('credentials/record-updated', (key) => {
      if (key !== SESSION_JOURNAL_KEY) return
      void store.synchronize().catch(() => undefined)
    })
    ctx.effect(() => () => {
      store.closed = true
      stop()
      for (const controller of store.revocations.values()) controller.abort(store.unavailableReason())
      store.revocations.clear()
      store.signIns.clear()
    }, 'crypto-auth: session lifetime')
    return store
  }

  /**
   * Validate and decode a session cookie for synchronous Connection admission.
   * @param headers - current request headers.
   * @returns the matching unexpired session, or undefined for any invalid, expired, or logged-out credential.
   */
  authenticate(headers: CryptoAuthHeaders): CryptoSession | undefined {
    if (this.closed) return undefined
    const value = cookiePairs(header(headers, 'cookie')).get(SESSION_COOKIE)
    const token = value === undefined ? undefined : this.verifyValue(value)
    if (token === undefined) return undefined
    const session = this.sessions.get(tokenHash(token))
    if (session === undefined) return undefined
    const now = Date.now()
    if (session.stored.expiresAt <= now || session.lastSeenAt + this.idleTimeoutMs <= now) return undefined
    session.lastSeenAt = now
    return session
  }

  /**
   * Create one single-use pending sign-in bound to a state, nonce, and signed CSRF cookie.
   * @param redirectUri - provider callback URL.
   * @param replaceTokenHash - current browser session to rotate after callback success.
   * @param cookiePath - public callback path that receives the CSRF cookie.
   * @returns values supplied to the adapter and the Set-Cookie value for the browser.
   */
  beginSignIn(redirectUri: string, replaceTokenHash?: string, cookiePath = '/auth/crypto'): {
    readonly state: string
    readonly nonce: string
    readonly csrfCookie: string
  } {
    this.pruneSignIns()
    const transactionId = randomBytes(18).toString('base64url')
    const state = randomBytes(32).toString('base64url')
    const nonce = randomBytes(32).toString('base64url')
    this.signIns.set(transactionId, {
      transactionId, state, nonce, redirectUri, cookiePath,
      expiresAt: Date.now() + this.signInTtlMs,
      ...replaceTokenHash === undefined ? {} : { replaceTokenHash },
    })
    const signature = this.sign(transactionId)
    return {
      state,
      nonce,
      csrfCookie: `${SIGN_IN_COOKIE}=${transactionId}.${signature}; ${cookieAttributes(cookiePath, Math.ceil(this.signInTtlMs / 1000), this.secure, 'Lax')}`,
    }
  }

  /**
   * Consume a pending sign-in after validating both state and the browser-bound CSRF cookie.
   * @param headers - callback request headers containing the CSRF cookie.
   * @param state - callback state query value.
   * @returns the original transaction facts, or undefined when no exact live transaction exists.
   */
  consumeSignIn(headers: CryptoAuthHeaders, state: string): PendingCompletion | undefined {
    this.pruneSignIns()
    const raw = cookiePairs(header(headers, 'cookie')).get(SIGN_IN_COOKIE)
    if (raw === undefined) return undefined
    const dot = raw.indexOf('.')
    if (dot <= 0) return undefined
    const transactionId = raw.slice(0, dot)
    const signature = raw.slice(dot + 1)
    if (!safeEqual(Buffer.from(signature), Buffer.from(this.sign(transactionId)))) return undefined
    const pending = this.signIns.get(transactionId)
    if (pending === undefined || pending.state !== state || pending.expiresAt <= Date.now()) return undefined
    this.signIns.delete(transactionId)
    return {
      state: pending.state,
      nonce: pending.nonce,
      redirectUri: pending.redirectUri,
      cookiePath: pending.cookiePath,
      ...pending.replaceTokenHash === undefined ? {} : { replaceTokenHash: pending.replaceTokenHash },
    }
  }

  /**
   * Issue a new browser session and cookie, optionally rotating out the browser's previous session.
   * @param identity - provider identity.
   * @param claims - Host-only provider claims.
   * @param credential - model credential returned by the platform adapter.
   * @param replaceTokenHash - previous session to revoke only after the replacement is committed.
   * @param sessionId - preallocated core session id used while fetching credentials; omitted creates a fresh id.
   * @param signInCookiePath - CSRF cookie path deleted when the session cookie replaces it.
   * @returns the session token and Set-Cookie value for the browser.
   */
  async issue(
    identity: CryptoIdentity,
    claims: CryptoSessionClaims,
    credential: CryptoPlatformCredential,
    replaceTokenHash?: string,
    sessionId = `s_${randomBytes(12).toString('base64url')}`,
    signInCookiePath = '/auth/crypto',
  ): Promise<{
    readonly token: string
    readonly session: CryptoSession
    readonly sessionCookie: string
    readonly clearSignInCookie: string
  }> {
    this.ensureOpen()
    const token = randomBytes(TOKEN_BYTES).toString('base64url')
    const hash = tokenHash(token)
    const now = Date.now()
    const rotated = replaceTokenHash === undefined ? undefined : this.sessions.get(replaceTokenHash)
    const stored: StoredSession = {
      sessionId,
      identity: { subject: identity.subject, displayName: identity.displayName },
      claims,
      credential: normalizeCredential(credential),
      createdAt: now,
      expiresAt: now + this.lifetimeMs,
    }
    const saved = await this.writeJournal((journal) => {
      journal.sessions[hash] = stored
      if (replaceTokenHash !== undefined) Reflect.deleteProperty(journal.sessions, replaceTokenHash)
    })
    const session = this.sessions.get(hash)
    if (saved === undefined || session === undefined) {
      throw new CryptoAuthError('Crypto authentication could not confirm the new browser session.', 'CRYPTO_AUTH_SESSION_INVALID')
    }
    if (rotated !== undefined) this.abortStored(rotated, 'Browser session rotated')
    return {
      token,
      session,
      sessionCookie: `${SESSION_COOKIE}=${token}.${this.sign(token)}; ${cookieAttributes('/', Math.floor(this.lifetimeMs / 1000), this.secure, 'Strict')}`,
      clearSignInCookie: `${SIGN_IN_COOKIE}=; ${cookieAttributes(signInCookiePath, 0, this.secure, 'Lax')}`,
    }
  }

  /**
   * Replace the stored model credential after a verified refresh.
   * @param session - session whose credential is being replaced.
   * @param credential - replacement model credential.
   * @returns the committed session.
   */
  async replaceCredential(session: CryptoSession, credential: CryptoPlatformCredential): Promise<CryptoSession> {
    this.ensureOpen()
    const normalized = normalizeCredential(credential)
    await this.writeJournal((journal) => {
      const current = journal.sessions[session.tokenHash]
      if (current !== undefined) current.credential = normalized
    })
    const updated = this.sessions.get(session.tokenHash)
    if (updated === undefined) {
      throw new CryptoAuthError(
        'The browser session ended while its platform credential was refreshing. Sign in again.',
        'CRYPTO_AUTH_SESSION_INVALID', { sessionExpired: true },
      )
    }
    return updated
  }

  /**
   * Mark the current credential rejected so the next authorization refreshes it instead of resending it.
   * @param session - session whose request received HTTP 401.
   * @param reject - whether to set or clear the rejected marker.
   */
  async markRejected(session: CryptoSession, reject = true): Promise<void> {
    if (this.closed) return
    await this.writeJournal((journal) => {
      const current = journal.sessions[session.tokenHash]
      if (current === undefined) return
      if (reject) current.credential.rejectedAt = Date.now()
      else Reflect.deleteProperty(current.credential, 'rejectedAt')
    })
  }

  /**
   * Revoke a session locally before provider logout, aborting requests that still carry its credential.
   * @param tokenHash - browser credential lookup key.
   * @returns the revoked Host-only session, or undefined when already absent.
   */
  async revoke(tokenHash: string): Promise<CryptoSession | undefined> {
    if (this.closed) return undefined
    const prior = this.sessions.get(tokenHash)
    if (prior !== undefined) {
      prior.lastSeenAt = -Infinity
      this.abortStored(prior, 'Browser session signed out')
    }
    await this.writeJournal((journal) => {
      Reflect.deleteProperty(journal.sessions, tokenHash)
    })
    return prior
  }

  /**
   * Test whether this open store still owns a browser session.
   * @param tokenHash - hash derived from the signed browser token.
   * @returns whether the token lookup currently resolves to a live stored session.
   */
  has(tokenHash: string): boolean {
    return !this.closed && this.sessions.has(tokenHash)
  }

  /**
   * Read one session by its Host-only cookie lookup key.
   * @param tokenHash - hash derived from the signed browser token.
   * @returns the session, including expired entries retained for cleanup.
   */
  get(tokenHash: string): CryptoSession | undefined {
    return this.closed ? undefined : this.sessions.get(tokenHash)
  }

  /**
   * Enumerate every current session for same-subject model authorization selection.
   * @returns an array snapshot of Host-only sessions.
   */
  list(): readonly CryptoSession[] {
    return [...this.sessions.values()]
  }

  /**
   * Build the signed browser logout cookie deletion.
   * @returns a Set-Cookie value with zero lifetime.
   */
  clearSessionCookie(): string {
    return `${SESSION_COOKIE}=; ${cookieAttributes('/', 0, this.secure, 'Strict')}`
  }

  /**
   * Return the abort signal used by requests carrying this session's credential.
   * @param session - current browser session.
   * @returns a signal aborted on logout or rotation.
   */
  revocationSignal(session: CryptoSession): AbortSignal {
    return this.controller(session.stored.sessionId).signal
  }

  private controller(sessionId: string): AbortController {
    const existing = this.revocations.get(sessionId)
    if (existing !== undefined) return existing
    const controller = new AbortController()
    this.revocations.set(sessionId, controller)
    return controller
  }

  private abortStored(session: CryptoSession, reason: string): void {
    const controller = this.revocations.get(session.stored.sessionId)
    controller?.abort(new CryptoAuthError(reason, 'CRYPTO_AUTH_SESSION_INVALID', { sessionExpired: true }))
    this.revocations.delete(session.stored.sessionId)
  }

  private sign(value: string): string {
    return createHmac('sha256', this.key).update(value).digest('base64url')
  }

  private verifyValue(value: string): string | undefined {
    const dot = value.indexOf('.')
    if (dot <= 0) return undefined
    const token = value.slice(0, dot)
    const signature = value.slice(dot + 1)
    if (!BASE64URL.test(token) || !safeEqual(Buffer.from(signature), Buffer.from(this.sign(token)))) return undefined
    return token
  }

  private pruneSignIns(): void {
    const now = Date.now()
    for (const [id, pending] of this.signIns) if (pending.expiresAt <= now) this.signIns.delete(id)
  }

  private unavailableReason(): CryptoAuthError {
    return new CryptoAuthError('Crypto authentication is shutting down.', 'CRYPTO_AUTH_SESSION_INVALID', { sessionExpired: true })
  }

  private ensureOpen(): void {
    if (this.closed) throw this.unavailableReason()
  }

  private async synchronize(): Promise<void> {
    if (this.closed) return
    this.synchronizing ??= (async () => {
      const record = await this.ctx.credentials.readRecord(SESSION_JOURNAL_KEY)
      const journal = decodeJournal(record)
      const now = Date.now()
      const expired: string[] = []
      this.sessions.clear()
      for (const [hash, stored] of Object.entries(journal.sessions)) {
        if (stored.expiresAt <= now) expired.push(hash)
        else this.sessions.set(hash, { tokenHash: hash, stored, lastSeenAt: now })
      }
    })().finally(() => { this.synchronizing = undefined })
    await this.synchronizing
  }

  private async writeJournal(mutate: (journal: Journal) => void): Promise<CredentialRecord | undefined> {
    this.ensureOpen()
    const saved = await this.ctx.credentials.modifyRecord(SESSION_JOURNAL_KEY, current => Promise.resolve().then(() => {
      const journal = decodeJournal(current)
      mutate(journal)
      return { kind: 'grant', payload: journal }
    }))
    const journal = decodeJournal(saved)
    this.sessions.clear()
    for (const [hash, stored] of Object.entries(journal.sessions)) {
      this.sessions.set(hash, { tokenHash: hash, stored, lastSeenAt: this.sessions.get(hash)?.lastSeenAt ?? Date.now() })
    }
    return saved
  }
}

async function loadSigningKey(ctx: Context): Promise<Buffer> {
  const read = (record: CredentialRecord | undefined): Buffer | undefined => {
    if (record === undefined) return undefined
    if (record.kind !== 'grant') throw invalidSigningKey()
    const parsed = signingKeySchema.safeParse(record.payload)
    if (!parsed.success || !BASE64URL.test(parsed.data.secret)) throw invalidSigningKey()
    const bytes = Buffer.from(parsed.data.secret, 'base64url')
    if (bytes.byteLength !== SECRET_BYTES) throw invalidSigningKey()
    return bytes
  }
  const existing = read(await ctx.credentials.readRecord(SESSION_SIGNING_KEY))
  if (existing !== undefined) return existing
  const created = randomBytes(SECRET_BYTES)
  const saved = await ctx.credentials.modifyRecord(SESSION_SIGNING_KEY, current => Promise.resolve(
    current === undefined
      ? { kind: 'grant', payload: { version: 1, secret: created.toString('base64url') } }
      : current,
  ))
  const key = read(saved)
  if (key === undefined) throw invalidSigningKey()
  return key
}

function invalidSigningKey(): CryptoAuthError {
  return new CryptoAuthError(
    'The Crypto authentication cookie signing record is invalid. Restore a compatible credential record before starting.',
    'CRYPTO_AUTH_SESSION_INVALID',
  )
}

function decodeJournal(record: CredentialRecord | undefined): Journal {
  if (record === undefined) return { version: 1, sessions: {} }
  if (record.kind !== 'grant') {
    throw new CryptoAuthError(
      'The Crypto authentication session record is not a grant. Restore a compatible record before starting.',
      'CRYPTO_AUTH_SESSION_INVALID',
    )
  }
  const parsed = journalSchema.safeParse(record.payload)
  if (!parsed.success) {
    throw new CryptoAuthError(
      'The Crypto authentication session record is invalid. Restore a compatible record before starting.',
      'CRYPTO_AUTH_SESSION_INVALID',
    )
  }
  for (const session of Object.values(parsed.data.sessions)) {
    let base: URL
    try { base = new URL(session.credential.baseUrl) }
    catch (_invalidStoredBaseUrl) {
      throw new CryptoAuthError(
        'The Crypto authentication session record contains an invalid model gateway URL.',
        'CRYPTO_AUTH_SESSION_INVALID',
      )
    }
    if ((base.protocol !== 'http:' && base.protocol !== 'https:') || base.username.length > 0 || base.password.length > 0) {
      throw new CryptoAuthError(
        'The Crypto authentication session record contains an unsafe model gateway URL.',
        'CRYPTO_AUTH_SESSION_INVALID',
      )
    }
  }
  return parsed.data
}

/**
 * Convert a validated day count to milliseconds.
 * @param days - nonnegative or positive day count supplied by validated configuration.
 * @returns the duration in milliseconds.
 */
export function daysToMs(days: number): number {
  return days * DAY_MS
}
