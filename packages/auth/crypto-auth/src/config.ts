/** Validated deployment configuration for Crypto authentication. */
import z from '@deepseek-ai/schemastery'
import type { CryptoAuthMode, CryptoQuotaStatus } from './types.ts'
import { CryptoAuthError } from './errors.ts'

/** Default public sign-in page path. */
export const CRYPTO_AUTH_LOGIN_PATH = '/auth/crypto/login'
/** Default sign-in start path. */
export const CRYPTO_AUTH_SIGN_IN_PATH = '/auth/crypto/sign-in'
/** Default external provider callback path. */
export const CRYPTO_AUTH_CALLBACK_PATH = '/auth/crypto/callback'
/** Default mock provider callback path. */
export const CRYPTO_AUTH_MOCK_CALLBACK_PATH = '/auth/crypto/mock/callback'
/** Public current-session status path. */
export const CRYPTO_AUTH_STATUS_PATH = '/auth/crypto/status'
/** Public logout path. */
export const CRYPTO_AUTH_LOGOUT_PATH = '/auth/crypto/logout'

/** Configuration accepted by the Cordis plugin and its generated catalog. */
export interface Config {
  /** `local` preserves launch-token authentication; `mock` enables the real local flow; `external` requires an adapter. */
  mode?: CryptoAuthMode
  /** Maximum session and cookie lifetime in days. */
  cookieMaxAgeDays?: number
  /** Inactivity lifetime checked at Connection admission. */
  sessionIdleTimeoutMs?: number
  /** Pending sign-in lifetime. */
  signInTtlMs?: number
  /** Deadline for one adapter call. */
  timeoutMs?: number
  /** Refresh a credential this long before its expiry. */
  credentialRefreshSkewMs?: number
  /** Force Secure cookies behind a TLS-terminating reverse proxy; HTTPS listeners are always Secure. */
  secureCookies?: boolean
  /** External provider issuer root. */
  issuer?: string
  /** External platform API base root when distinct from {@link issuer}. */
  baseUrl?: string
  /** External client identifier. */
  clientId?: string
  /** Credential-reference name for the external client secret; the secret itself is never configuration. */
  clientSecretEnv?: string
  /** Absolute provider callback URL served by this Harness. */
  redirectUri?: string
  /** Optional provider logout or revocation URL supplied to the adapter. */
  logoutUrl?: string
  /** Absolute API-management credential endpoint supplied to the adapter. */
  apiCredentialEndpoint?: string
  /** Cordis service key of the explicitly mounted external adapter provider. */
  adapterService?: string
  /** Mock identity subject. */
  mockSubject?: string
  /** Mock identity display name. */
  mockDisplayName?: string
  /** Mock model gateway base URL. */
  mockPlatformBaseUrl?: string
  /** Mock platform API key; never present in browser state or logs. */
  mockApiKey?: string
  /** Mock credential lifetime from each fetch or refresh. */
  mockCredentialLifetimeMs?: number
  /** Mock quota state. */
  mockQuotaStatus?: CryptoQuotaStatus
  /** Mock remaining quota when numeric. */
  mockQuotaRemaining?: number
  /** Mock quota limit when numeric. */
  mockQuotaLimit?: number
  /** Mock quota unit. */
  mockQuotaUnit?: string
}

/** Schema defaults and bounds; cross-field requirements are checked by {@link resolveConfig}. */
export const Config: z<Config, ParsedConfig> = z.object({
  mode: z.union(['local', 'mock', 'external']).default('local'),
  cookieMaxAgeDays: z.number().step(1).min(1).max(365).default(30),
  sessionIdleTimeoutMs: z.number().step(1).min(60_000).max(2_592_000_000).default(86_400_000),
  signInTtlMs: z.number().step(1).min(60_000).max(3_600_000).default(600_000),
  timeoutMs: z.number().step(1).min(1_000).max(120_000).default(10_000),
  credentialRefreshSkewMs: z.number().step(1).min(0).max(3_600_000).default(60_000),
  secureCookies: z.boolean(),
  issuer: z.string(),
  baseUrl: z.string(),
  clientId: z.string().min(1),
  clientSecretEnv: z.string().min(1),
  redirectUri: z.string(),
  logoutUrl: z.string(),
  apiCredentialEndpoint: z.string(),
  adapterService: z.string().pattern(/^[A-Za-z][A-Za-z0-9.-]*$/u).default('cryptoAuthExternal'),
  mockSubject: z.string().min(1).default('mock-user'),
  mockDisplayName: z.string().min(1).default('Mock user'),
  mockPlatformBaseUrl: z.string().default('https://mock-platform.invalid'),
  mockApiKey: z.string().min(1).default('crypto-mock-api-key').role('secret'),
  mockCredentialLifetimeMs: z.number().step(1).min(1_000).max(2_592_000_000).default(3_600_000),
  mockQuotaStatus: z.union(['available', 'low', 'exhausted', 'unknown']).default('available'),
  mockQuotaRemaining: z.number().min(0),
  mockQuotaLimit: z.number().min(0),
  mockQuotaUnit: z.string().min(1).default('tokens'),
})

/** Fully resolved configuration used after plugin activation. */
export interface ResolvedConfig {
  /** Selected authentication mode. */
  readonly mode: CryptoAuthMode
  /** Maximum session and cookie lifetime in days. */
  readonly cookieMaxAgeDays: number
  /** Inactivity lifetime in milliseconds. */
  readonly sessionIdleTimeoutMs: number
  /** Pending sign-in lifetime in milliseconds. */
  readonly signInTtlMs: number
  /** Per-operation adapter timeout in milliseconds. */
  readonly timeoutMs: number
  /** Credential refresh lead time in milliseconds. */
  readonly credentialRefreshSkewMs: number
  /** Whether cookies always carry the Secure attribute. */
  readonly secureCookies: boolean
  /** Cordis service key for an external adapter. */
  readonly adapterService: string
  /** Mock identity subject. */
  readonly mockSubject: string
  /** Mock display name. */
  readonly mockDisplayName: string
  /** Mock gateway base URL. */
  readonly mockPlatformBaseUrl: string
  /** Mock API key retained only on the Host. */
  readonly mockApiKey: string
  /** Mock credential lifetime in milliseconds. */
  readonly mockCredentialLifetimeMs: number
  /** Mock quota status. */
  readonly mockQuotaStatus: CryptoQuotaStatus
  /** Mock quota unit. */
  readonly mockQuotaUnit: string
  /** External issuer root. */
  readonly issuer?: string | undefined
  /** External API-management base URL. */
  readonly baseUrl?: string | undefined
  /** External client identifier. */
  readonly clientId?: string | undefined
  /** Credential-reference name for the external client secret. */
  readonly clientSecretEnv?: string | undefined
  /** Absolute provider callback URL. */
  readonly redirectUri?: string | undefined
  /** Optional provider logout URL. */
  readonly logoutUrl?: string | undefined
  /** Absolute API-management credential endpoint. */
  readonly apiCredentialEndpoint?: string | undefined
  /** Mock quota remaining value. */
  readonly mockQuotaRemaining?: number | undefined
  /** Mock quota limit value. */
  readonly mockQuotaLimit?: number | undefined
}

type ParsedConfig = Omit<ResolvedConfig, 'secureCookies'> & {
  readonly secureCookies?: boolean
}

function httpUrl(value: string, field: string): URL {
  let parsed: URL
  try { parsed = new URL(value) }
  catch (cause) {
    throw new CryptoAuthError(`crypto-auth: ${field} must be an absolute HTTP(S) URL.`, 'CRYPTO_AUTH_INVALID_CONFIG', { cause })
  }
  if ((parsed.protocol !== 'http:' && parsed.protocol !== 'https:') || parsed.username.length > 0 || parsed.password.length > 0) {
    throw new CryptoAuthError(
      `crypto-auth: ${field} must use HTTP(S) and must not contain credentials.`,
      'CRYPTO_AUTH_INVALID_CONFIG',
    )
  }
  return parsed
}

/**
 * Resolve defaults, validate URL fields, and enforce mode-specific requirements at plugin load.
 * @param input - deployment configuration before mode-specific validation.
 * @param protocol - active Web listener protocol.
 * @returns a validated immutable configuration.
 * @throws {CryptoAuthError} code `CRYPTO_AUTH_INVALID_CONFIG` for invalid or incomplete deployment values.
 */
export function resolveConfig(input: Config, protocol: 'http:' | 'https:'): ResolvedConfig {
  const parsed = Config(input)
  for (const [field, value] of [
    ['issuer', parsed.issuer], ['baseUrl', parsed.baseUrl], ['redirectUri', parsed.redirectUri],
    ['logoutUrl', parsed.logoutUrl], ['apiCredentialEndpoint', parsed.apiCredentialEndpoint],
    ['mockPlatformBaseUrl', parsed.mockPlatformBaseUrl],
  ] as const) {
    if (value !== undefined) httpUrl(value, field)
  }
  if (parsed.clientSecretEnv !== undefined && !/^[A-Za-z_][A-Za-z0-9_]*$/u.test(parsed.clientSecretEnv)) {
    throw new CryptoAuthError(
      'crypto-auth: clientSecretEnv must name an environment credential reference, not contain the secret.',
      'CRYPTO_AUTH_INVALID_CONFIG',
    )
  }
  if (parsed.mode === 'external') {
    if (parsed.issuer === undefined && parsed.baseUrl === undefined) {
      throw new CryptoAuthError(
        'crypto-auth: external mode requires issuer or baseUrl, clientId, redirectUri, and apiCredentialEndpoint.',
        'CRYPTO_AUTH_INVALID_CONFIG',
      )
    }
    if (parsed.clientId === undefined || parsed.redirectUri === undefined || parsed.apiCredentialEndpoint === undefined) {
      throw new CryptoAuthError(
        'crypto-auth: external mode requires issuer or baseUrl, clientId, redirectUri, and apiCredentialEndpoint.',
        'CRYPTO_AUTH_INVALID_CONFIG',
      )
    }
    const redirect = httpUrl(parsed.redirectUri, 'redirectUri')
    if (redirect.pathname === '/' || redirect.search.length > 0 || redirect.hash.length > 0) {
      throw new CryptoAuthError(
        'crypto-auth: external redirectUri must name a dedicated callback path without query or fragment.',
        'CRYPTO_AUTH_INVALID_CONFIG',
      )
    }
  }
  return {
    mode: parsed.mode,
    cookieMaxAgeDays: parsed.cookieMaxAgeDays,
    sessionIdleTimeoutMs: parsed.sessionIdleTimeoutMs,
    signInTtlMs: parsed.signInTtlMs,
    timeoutMs: parsed.timeoutMs,
    credentialRefreshSkewMs: parsed.credentialRefreshSkewMs,
    secureCookies: protocol === 'https:' || parsed.secureCookies === true,
    adapterService: parsed.adapterService,
    mockSubject: parsed.mockSubject,
    mockDisplayName: parsed.mockDisplayName,
    mockPlatformBaseUrl: parsed.mockPlatformBaseUrl,
    mockApiKey: parsed.mockApiKey,
    mockCredentialLifetimeMs: parsed.mockCredentialLifetimeMs,
    mockQuotaStatus: parsed.mockQuotaStatus,
    mockQuotaUnit: parsed.mockQuotaUnit,
    ...parsed.issuer === undefined ? {} : { issuer: parsed.issuer },
    ...parsed.baseUrl === undefined ? {} : { baseUrl: parsed.baseUrl },
    ...parsed.clientId === undefined ? {} : { clientId: parsed.clientId },
    ...parsed.clientSecretEnv === undefined ? {} : { clientSecretEnv: parsed.clientSecretEnv },
    ...parsed.redirectUri === undefined ? {} : { redirectUri: parsed.redirectUri },
    ...parsed.logoutUrl === undefined ? {} : { logoutUrl: parsed.logoutUrl },
    ...parsed.apiCredentialEndpoint === undefined ? {} : { apiCredentialEndpoint: parsed.apiCredentialEndpoint },
    ...parsed.mockQuotaRemaining === undefined ? {} : { mockQuotaRemaining: parsed.mockQuotaRemaining },
    ...parsed.mockQuotaLimit === undefined ? {} : { mockQuotaLimit: parsed.mockQuotaLimit },
  }
}
