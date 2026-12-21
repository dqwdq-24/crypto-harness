/**
 * Single-source Crypto Harness identity, compatibility, palette, and asset
 * path constants for dependency-free use by Host and Client packages.
 * @module @deepseek-ai/dsh-brand-config
 */

/** Brand colors for the Crypto Harness identity. */
export interface BrandPalette {
  /** Primary dark canvas and logo background. */
  readonly darkBackground: '#181A1C'
  /** Neutral light canvas derived from the brand's cool blue-gray family. */
  readonly lightBackground: '#F6F8FC'
  /** Primary blue accent. */
  readonly primaryBlue: '#7EA0DD'
  /** Start of the light-blue gradient. */
  readonly lightBlueStart: '#91B2E8'
  /** End of the light-blue gradient. */
  readonly lightBlueEnd: '#D3E1FD'
  /** Light gray used by the logo mark on dark surfaces. */
  readonly logoGrayLight: '#B9B9B9'
  /** Dark gray used by the logo mark on light surfaces. */
  readonly logoGrayDark: '#757575'
}

/** Repository-relative canonical paths of the derived brand images. */
export interface BrandAssetPaths {
  /** Square logo mark derived from `assets/crypto-logo-white.jpg` for icons and compact placements. */
  readonly mark: 'assets/brand/mark.png'
}

/** Frozen product identity and compatibility names shared by every runtime. */
export interface BrandConfig {
  /** Full product display name. */
  readonly displayName: 'Crypto Harness'
  /** Short product name for prose and compact interfaces. */
  readonly shortName: 'Crypto'
  /** Two-letter code for severely constrained spaces. */
  readonly shortCode: 'CH'
  /** Primary command name. */
  readonly cliName: 'crypto-harness'
  /** Compatibility command name retained during migration. */
  readonly legacyCliName: 'dsh'
  /** Prefix for new user-visible environment variables. */
  readonly envPrefix: 'CRYPTO_'
  /** Prefix for compatible legacy environment variables. */
  readonly legacyEnvPrefix: 'DSH_'
  /** Default user home directory name. */
  readonly homeDirName: '.crypto-harness'
  /** Legacy user home directory name read during migration. */
  readonly legacyHomeDirName: '.dsh'
  /** Workspace directory name for plugins created by this product. */
  readonly workspacePluginDirName: '.crypto-harness-created-plugins'
  /** Legacy workspace plugin directory name read during migration. */
  readonly legacyWorkspacePluginDirName: '.dsh-created-plugins'
  /** Product positioning that distinguishes cryptanalysis from cryptocurrency. */
  readonly positioning: 'cryptanalysis (密码分析) agent harness'
  /** Frozen palette for the Crypto Harness identity. */
  readonly palette: BrandPalette
  /** Repository-relative source paths for derived logo assets. */
  readonly assets: BrandAssetPaths
}

/** Source of an environment setting selected through the brand-prefixed compatibility rule. */
export type BrandEnvSource = 'current' | 'legacy'

/** One nonblank environment value selected from the current prefix or its legacy fallback. */
export interface BrandEnvSelection {
  /** Exact environment variable name that supplied the value. */
  readonly name: string
  /** Nonblank value exactly as supplied by the environment. */
  readonly value: string
  /** Whether the current or compatibility prefix supplied the value. */
  readonly source: BrandEnvSource
}

const PALETTE: BrandPalette = Object.freeze({
  darkBackground: '#181A1C',
  lightBackground: '#F6F8FC',
  primaryBlue: '#7EA0DD',
  lightBlueStart: '#91B2E8',
  lightBlueEnd: '#D3E1FD',
  logoGrayLight: '#B9B9B9',
  logoGrayDark: '#757575',
} as const)

const ASSETS: BrandAssetPaths = Object.freeze({
  mark: 'assets/brand/mark.png',
} as const)

/** Frozen Crypto Harness identity and compatibility constants. */
export const BRAND: BrandConfig = Object.freeze({
  displayName: 'Crypto Harness',
  shortName: 'Crypto',
  shortCode: 'CH',
  cliName: 'crypto-harness',
  legacyCliName: 'dsh',
  envPrefix: 'CRYPTO_',
  legacyEnvPrefix: 'DSH_',
  homeDirName: '.crypto-harness',
  legacyHomeDirName: '.dsh',
  workspacePluginDirName: '.crypto-harness-created-plugins',
  legacyWorkspacePluginDirName: '.dsh-created-plugins',
  positioning: 'cryptanalysis (密码分析) agent harness',
  palette: PALETTE,
  assets: ASSETS,
} as const)

/**
 * Read one user-visible setting from the current brand environment prefix,
 * falling back to the matching legacy prefix. A missing or whitespace-only
 * current value falls back; the first nonblank value is returned unchanged.
 * @param env - environment mapping to inspect.
 * @param suffix - uppercase setting suffix appended to each prefix, such as `HOME`.
 * @returns the selected value and its exact variable name, or undefined when both names are unset or blank.
 */
export function readBrandEnv(
  env: Readonly<Record<string, string | undefined>>,
  suffix: string,
): BrandEnvSelection | undefined {
  const currentName = `${BRAND.envPrefix}${suffix}`
  const current = Object.hasOwn(env, currentName) ? env[currentName] : undefined
  if (current !== undefined && current.trim().length > 0) {
    return { name: currentName, value: current, source: 'current' }
  }
  const legacyName = `${BRAND.legacyEnvPrefix}${suffix}`
  const legacy = Object.hasOwn(env, legacyName) ? env[legacyName] : undefined
  if (legacy === undefined || legacy.trim().length === 0) return undefined
  return { name: legacyName, value: legacy, source: 'legacy' }
}
