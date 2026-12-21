/** Platform-credential model provider over the existing Messages adapter transport. */
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-crypto-auth'
import type {} from '@deepseek-ai/dsh-crypto-tenant'
import { CryptoAuthError, type CryptoAuthorization } from '@deepseek-ai/dsh-crypto-auth'
import { ACCOUNT_QUOTA_EXCEEDED_CODE, LlmError, RetryPolicySchema } from '@deepseek-ai/dsh-llm'
import type { GenerateOptions, ModelModality, RetryPolicyConfig } from '@deepseek-ai/dsh-llm'
import {
  registerDeepSeekProvider,
  resolveAdapterOptions,
} from '@deepseek-ai/dsh-llm-deepseek'
import type { DeepSeekCatalogModel, DeepSeekRequestAuth, ResolvedDeepSeekOptions } from '@deepseek-ai/dsh-llm-deepseek'
import z from '@deepseek-ai/schemastery'

/** Stable plugin name. */
export const name = 'llm-crypto-platform'
/** Services required for model registration and signed-in platform credentials. */
export const inject = ['llm', 'cryptoAuth']

/** Deployment model route and transport catalog. The gateway URL and key come from crypto-auth. */
export interface Config {
  /** Provider route written into model selections, for example `crypto-platform`. */
  provider: string
  /** Provider label shown by model selectors. */
  displayName: string
  /** Optional deployment thinking policy. */
  thinking: 'enabled' | 'disabled'
  /** Optional default reasoning effort. */
  reasoningEffort?: 'off' | 'low' | 'high' | 'max' | null
  /** Default output cap per request. */
  maxTokens: number
  /** Context capacity used when a model entry omits its own. */
  defaultContextWindow: number
  /** Selectable model catalog; no model names are supplied by the auth package. */
  models: DeepSeekCatalogModel[]
  /** Model stream idle deadline. */
  streamIdleTimeoutMs: number
  /** Maximum accumulated file-referenced image bytes in one request. */
  maxRequestFilesBytes: number
  /** Maximum accumulated inline base64 image bytes after file fallback. */
  maxInlineRequestImageBytes: number
  /** Maximum number of images represented by one request. */
  maxImagesPerRequest: number
  /** Raw-byte removal step when a file-referenced request exceeds its bound. */
  imageOffloadByteQuantum: number
  /** Base64-byte removal step when the inline fallback exceeds its bound. */
  inlineImageOffloadByteQuantum: number
  /** Image-count removal step for an oversized request. */
  imageOffloadCountQuantum: number
  /** Simultaneous file uploads allowed for one model request. */
  fileUploadConcurrency: number
  /** Additional file-upload attempts after a retryable platform failure. */
  fileUploadMaxRetries: number
  /** Wait in milliseconds before retrying a file upload. */
  fileUploadRetryDelayMs: number
  /** Deadline for one file API request. */
  filesApiTimeoutMs: number
  /** Explicit lifetime assigned to an uploaded file. */
  fileExpiresAfterSeconds: number
  /** Remaining file lifetime below which the upload is replaced. */
  fileRefreshMarginSeconds: number
  /** Oldest owned files removed before one quota-recovery retry. */
  fileQuotaCleanupBatch: number
  /** Provider-owned model request retry policy. */
  retryPolicy?: RetryPolicyConfig | null
}

const MODALITIES = ['text', 'image'] as const satisfies readonly ModelModality[]
const modelSchema: z<DeepSeekCatalogModel> = z.object({
  id: z.string().required(),
  name: z.string(),
  description: z.string(),
  contextWindow: z.number().step(1).min(1),
  maxTokens: z.number().step(1).min(1),
  imagePixelBudget: z.union([z.number().step(1).min(1), 'low']),
  imageTargetBytes: z.number().step(1).min(1).max(33_554_432),
  systemPromptUpdate: z.const('in-history'),
  toolUpdate: z.union(['in-history', 'addition-only']),
  inputModalities: z.array(z.union(MODALITIES)).min(1).default(['text']),
})

/** Validated deployment configuration; route and catalog have no implicit vendor defaults. */
export const Config: z<Partial<Config>, Config> = z.object({
  provider: z.string().pattern(/\S/u).default('crypto-platform'),
  displayName: z.string().pattern(/\S/u).default('Crypto Platform'),
  thinking: z.union(['enabled', 'disabled']).default('enabled'),
  reasoningEffort: z.union(['off', 'low', 'high', 'max']),
  maxTokens: z.number().step(1).min(1).max(Number.MAX_SAFE_INTEGER).default(32_000),
  defaultContextWindow: z.number().step(1).min(1).default(128_000),
  models: z.array(modelSchema).default([]),
  streamIdleTimeoutMs: z.number().min(Number.MIN_VALUE).max(2_147_483_647).default(300_000),
  maxRequestFilesBytes: z.number().step(1).min(1).default(134_217_728),
  maxInlineRequestImageBytes: z.number().step(1).min(1).default(20_971_520),
  maxImagesPerRequest: z.number().step(1).min(1).default(600),
  imageOffloadByteQuantum: z.number().step(1).min(1).default(67_108_864),
  inlineImageOffloadByteQuantum: z.number().step(1).min(1).default(10_485_760),
  imageOffloadCountQuantum: z.number().step(1).min(1).default(20),
  fileUploadConcurrency: z.number().step(1).min(1).max(3).default(3),
  fileUploadMaxRetries: z.number().step(1).min(0).max(2).default(2),
  fileUploadRetryDelayMs: z.number().step(1).min(1).max(2_147_483_647).default(500),
  filesApiTimeoutMs: z.number().min(Number.MIN_VALUE).max(2_147_483_647).default(20_000),
  fileExpiresAfterSeconds: z.number().step(1).min(3_600).max(2_592_000).default(604_800),
  fileRefreshMarginSeconds: z.number().step(1).min(0).default(3_600),
  fileQuotaCleanupBatch: z.number().step(1).min(1).max(1_000).default(100),
  retryPolicy: RetryPolicySchema,
})

const UNRESOLVED_BASE_URL = 'http://127.0.0.1'

function mapCredentialFailure(error: unknown): LlmError {
  if (!(error instanceof CryptoAuthError)) return new LlmError('Crypto platform credential authorization failed.', 'AUTH', { cause: error })
  switch (error.code) {
    case 'CRYPTO_AUTH_QUOTA_EXHAUSTED':
      return new LlmError(error.message, ACCOUNT_QUOTA_EXCEEDED_CODE, { cause: error })
    case 'CRYPTO_AUTH_SESSION_INVALID':
    case 'CRYPTO_AUTH_SESSION_EXPIRED':
    case 'CRYPTO_AUTH_CREDENTIAL_MISSING':
    case 'CRYPTO_AUTH_CREDENTIAL_EXPIRED':
    case 'CRYPTO_AUTH_CREDENTIAL_REJECTED':
      return new LlmError(error.message, 'ACCOUNT_SIGN_IN_REQUIRED', { cause: error })
    default:
      return new LlmError(error.message, 'ACCOUNT_TOKEN_INVALID', { cause: error })
  }
}

/**
 * Register one platform model route whose credentials belong to the currently signed-in browser session.
 * @param ctx - Host with LLM and Crypto authentication services.
 * @param config - provider identity, model catalog, and request transport settings.
 */
export function apply(ctx: Context, config: Config): void {
  const provider = config.provider
  const settingsNs = name
  const resolve = (baseURL: string): ResolvedDeepSeekOptions =>
    resolveAdapterOptions({
      baseURL,
      thinking: config.thinking,
      ...config.reasoningEffort === null || config.reasoningEffort === undefined ? {} : { reasoningEffort: config.reasoningEffort },
      maxTokens: config.maxTokens,
      defaultContextWindow: config.defaultContextWindow,
      models: config.models,
      streamIdleTimeoutMs: config.streamIdleTimeoutMs,
      maxRequestFilesBytes: config.maxRequestFilesBytes,
      maxInlineRequestImageBytes: config.maxInlineRequestImageBytes,
      maxImagesPerRequest: config.maxImagesPerRequest,
      imageOffloadByteQuantum: config.imageOffloadByteQuantum,
      inlineImageOffloadByteQuantum: config.inlineImageOffloadByteQuantum,
      imageOffloadCountQuantum: config.imageOffloadCountQuantum,
      fileUploadConcurrency: config.fileUploadConcurrency,
      fileUploadMaxRetries: config.fileUploadMaxRetries,
      fileUploadRetryDelayMs: config.fileUploadRetryDelayMs,
      filesApiTimeoutMs: config.filesApiTimeoutMs,
      fileExpiresAfterSeconds: config.fileExpiresAfterSeconds,
      fileRefreshMarginSeconds: config.fileRefreshMarginSeconds,
      fileQuotaCleanupBatch: config.fileQuotaCleanupBatch,
      ...config.retryPolicy === null || config.retryPolicy === undefined ? {} : { retryPolicy: config.retryPolicy },
    }, undefined)
  const placeholder = resolve(UNRESOLVED_BASE_URL)
  const resolveAuth = async (
    _connection: ResolvedDeepSeekOptions,
    _endpoint: string,
    signal?: AbortSignal,
    sessionId?: GenerateOptions['sessionId'],
  ): Promise<DeepSeekRequestAuth | undefined> => {
    let userId: string | undefined
    if (ctx.cryptoAuth.mode !== 'local') {
      if (sessionId === undefined) {
        throw new LlmError(
          'A Crypto Harness Session is required to select the signed-in user model credential.',
          'ACCOUNT_SIGN_IN_REQUIRED',
        )
      }
      const tenants = ctx.get('cryptoTenants')
      userId = tenants?.sessionOwner(sessionId)
      if (userId === undefined) {
        throw new LlmError(
          'This Session has no Crypto user owner, so it cannot use a signed-in user model credential.',
          'ACCOUNT_SIGN_IN_REQUIRED',
        )
      }
    }
    let baseUrl: string
    let credential: CryptoAuthorization
    try {
      baseUrl = (await ctx.cryptoAuth.connection(signal, userId)).baseUrl
      credential = await ctx.cryptoAuth.authorize({
        consumer: name,
        destination: baseUrl,
        ...(userId === undefined ? {} : { userId }),
      }, signal)
    } catch (error) {
      throw mapCredentialFailure(error)
    }
    return {
      headers: credential.headers,
      baseURL: baseUrl,
      revoked: credential.revoked,
      onRequestError: async (error) => {
        if (credential.revoked.aborted) {
          return new LlmError(
            'The API management session signed out before this model request finished. Sign in again.',
            'ACCOUNT_SIGN_IN_REQUIRED', { cause: error },
          )
        }
        if (!(error instanceof LlmError)) return error
        if (error.code === 'QUOTA' || error.failure.status === 402) {
          return new LlmError(error.message, ACCOUNT_QUOTA_EXCEEDED_CODE, { ...error.failure, cause: error })
        }
        if (error.failure.status !== 401) return error
        await credential.reject()
        return new LlmError(
          'The API management platform rejected the model credential. Crypto Harness invalidated it and will refresh on the next request.',
          'ACCOUNT_TOKEN_INVALID', { ...error.failure, cause: error },
        )
      },
    }
  }
  const missingCredential = () => new LlmError(
    'Sign in to Crypto Harness with an API management platform account before using the Crypto Platform model provider.',
    'ACCOUNT_SIGN_IN_REQUIRED',
  )
  ctx.llm.registerConfigurableProviders([
    { provider, displayName: config.displayName, settingsNs, settingsPath: [] },
  ])
  registerDeepSeekProvider<ResolvedDeepSeekOptions>(ctx, provider, {
    providerName: config.displayName,
    options: () => placeholder,
    resolveAuth,
    missingCredential,
    discoverModels: () => {
      return Promise.resolve(config.models.map(model => ({
        provider,
        id: model.id,
        name: model.name ?? model.id,
        ...model.description === undefined ? {} : { description: model.description },
        ...model.inputModalities === undefined ? {} : { inputModalities: model.inputModalities },
      })))
    },
  })
}

/** Cordis plugin module that registers the platform-credential model route. */
export default { name, inject, Config, apply }
