/** Validated deployment configuration for tenant ownership and workspace roots. */
import { posix, win32 } from 'node:path'
import z from '@deepseek-ai/schemastery'
import { dshHomePath } from '@deepseek-ai/dsh-home-paths'
import { CryptoTenantError } from './error.ts'

/** Configuration accepted by the Cordis plugin and its generated catalog. */
export interface Config {
  /**
   * Absolute root containing one directory per Crypto user. The default is
   * `dshHomePath('tenants')`, resolved when the plugin loads.
   */
  readonly tenantsRoot?: string
}

/** Validated tenant configuration after the default root has been resolved. */
export interface ResolvedConfig {
  /** Absolute root containing one directory per Crypto user. */
  readonly tenantsRoot: string
}

/** Configuration schema for the tenant service. */
export const Config: z<Config> = z.object({
  tenantsRoot: z.string().min(1),
})

function fullyQualified(path: string, platform: NodeJS.Platform): boolean {
  if (platform !== 'win32') return posix.isAbsolute(path)
  const root = win32.parse(path).root
  return win32.isAbsolute(path) && root !== '\\' && root !== '/'
}

/**
 * Resolve the default tenant root and reject relative, blank, and NUL-containing paths.
 * @param input - deployment configuration.
 * @param platform - Host platform used for absolute-path validation.
 * @returns the validated normalized configuration.
 * @throws {CryptoTenantError} code `CRYPTO_TENANT_INVALID_CONFIG` for an unusable root.
 */
export function resolveConfig(
  input: Config = {},
  platform: NodeJS.Platform = process.platform,
): ResolvedConfig {
  const configured = input.tenantsRoot ?? dshHomePath('tenants')
  if (configured.trim().length === 0 || configured.includes('\0')
    || !fullyQualified(configured, platform)) {
    throw new CryptoTenantError(
      'crypto-tenant: tenantsRoot must be a fully qualified directory path without NUL bytes.',
      'CRYPTO_TENANT_INVALID_CONFIG',
    )
  }
  const paths = platform === 'win32' ? win32 : posix
  return { tenantsRoot: paths.normalize(configured) }
}
