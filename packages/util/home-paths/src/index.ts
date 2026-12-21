/**
 * Shared filesystem path helpers for Crypto Harness user data.
 *
 * @module @deepseek-ai/dsh-home-paths
 */

import { statSync } from 'node:fs'
import { opendir, realpath } from 'node:fs/promises'
import { homedir } from 'node:os'
import { basename, dirname, join, resolve } from 'node:path'
import { BRAND, readBrandEnv } from '@deepseek-ai/dsh-brand-config'
import { HarnessError } from '@deepseek-ai/dsh-error'

/** Directory name for the current Harness home under the OS home. */
export const DSH_HOME_DIR_NAME = BRAND.homeDirName

/** Directory name of the legacy Harness home read while the new default is absent. */
export const LEGACY_DSH_HOME_DIR_NAME = BRAND.legacyHomeDirName

/** Stable user-facing display form for the current default Harness home. */
export const DEFAULT_DSH_HOME_DISPLAY = `~/${DSH_HOME_DIR_NAME}`

/** Stable user-facing display form for the legacy default Harness home during migration. */
export const LEGACY_DSH_HOME_DISPLAY = `~/${LEGACY_DSH_HOME_DIR_NAME}`

/** Compatibility environment variable that overrides the default Harness home. */
export const DSH_HOME_ENV = `${BRAND.legacyEnvPrefix}HOME` as const

/** Preferred environment variable that overrides the default Harness home. */
export const CRYPTO_HOME_ENV = `${BRAND.envPrefix}HOME` as const

/** Directory name for the default shared agent configuration root under the OS home. */
export const AGENTS_HOME_DIR_NAME = '.agents'

/** Stable user-facing display form for the default shared agent configuration root. */
export const DEFAULT_AGENTS_HOME_DISPLAY = `~/${AGENTS_HOME_DIR_NAME}`

/** Environment variable that overrides the default shared agent configuration root. */
export const AGENTS_HOME_ENV = 'DSH_AGENTS_HOME'

/** Machine-routable failure from an unusable Harness home path. */
export type HomePathErrorCode = 'INVALID_HOME_PATH'

/** A blank, NUL-containing, or unsupported tilde path supplied to home resolution. */
export class HomePathError extends HarnessError {
  override readonly code: HomePathErrorCode

  /**
   * Create a path-validation failure.
   * @param message - actionable description naming the invalid path source and correction.
   */
  constructor(message: string) {
    super(message, 'INVALID_HOME_PATH')
    this.name = 'HomePathError'
    this.code = 'INVALID_HOME_PATH'
  }
}

/**
 * How a Harness home was selected.
 *
 * `legacy-default` means the current default directory is absent and the
 * existing legacy default directory is being read during migration.
 */
export type HarnessHomeResolution =
  | { readonly kind: 'configured'; readonly path: string }
  | { readonly kind: 'environment'; readonly path: string; readonly envName: string }
  | { readonly kind: 'default'; readonly path: string }
  | { readonly kind: 'legacy-default'; readonly path: string; readonly defaultPath: string }

/**
 * Give a native filesystem watcher one canonical spelling of a path, even
 * when its final components do not exist yet. The deepest existing ancestor
 * is resolved through {@link realpath}; when a suffix is missing, that
 * ancestor is also proved to be an enumerable directory before the suffix is
 * restored. This prevents Windows from treating a regular-file ancestor as
 * ordinary absence, and prevents short-name aliases from being mixed with
 * long paths emitted by the native watcher backend.
 * @param path - Watch target or root, resolved against the current directory.
 * @returns the target with its existing ancestor canonicalized.
 * @throws when ancestor traversal encounters an error other than absence, or
 * the existing ancestor of a missing suffix is not an enumerable directory.
 */
export async function canonicalizeWatchPath(path: string): Promise<string> {
  let current = resolve(path)
  const missing: string[] = []
  while (true) {
    try {
      const canonical = await realpath(current)
      if (missing.length > 0) {
        // A Windows file-as-parent probe reports ENOENT. Opening the resolved
        // ancestor preserves the cross-platform directory requirement.
        const directory = await opendir(canonical)
        await directory.close()
      }
      return join(canonical, ...missing.reverse())
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code !== 'ENOENT') throw error
      const parent = dirname(current)
      /* v8 ignore next -- a filesystem root exists, so traversal resolves before this guard */
      if (parent === current) throw error
      missing.push(basename(current))
      current = parent
    }
  }
}

/**
 * Resolve the current default Harness home using Node's platform path rules.
 * @param homeDirectory - operating-system home directory; defaults to the current user's home.
 * @returns the absolute default harness home path.
 */
export function defaultHarnessHome(homeDirectory: string = homedir()): string {
  return join(homeDirectory, DSH_HOME_DIR_NAME)
}

/**
 * Compatibility name for {@link defaultHarnessHome}.
 * @param homeDirectory - operating-system home directory; defaults to the current user's home.
 * @returns the current default Harness home path.
 */
export function defaultDshHome(homeDirectory: string = homedir()): string {
  return defaultHarnessHome(homeDirectory)
}

/**
 * Resolve the default shared agent configuration root using Node's platform path rules.
 * @returns the absolute default shared agent configuration root.
 */
export function defaultAgentsHome(): string {
  return join(homedir(), AGENTS_HOME_DIR_NAME)
}

/**
 * Expand supported tilde prefixes against the operating-system home.
 * @param path - configured path that may begin with `~`, `~/`, or `~\`.
 * @returns the expanded path, or the original value when no supported prefix is present.
 */
export function expandHomePath(path: string): string {
  if (path === '~') return homedir()
  if (path.startsWith('~/') || path.startsWith('~\\')) return join(homedir(), path.slice(2))
  return path
}

/**
 * Resolve one user-data root from an explicit path, an environment override, and a default.
 * @param configured - explicit path, which has highest precedence.
 * @param env - environment mapping to read.
 * @param envName - environment variable that overrides the default.
 * @param fallback - default root, used when neither the explicit path nor the environment provides one.
 * @returns the normalized absolute root.
 */
function resolveRoot(
  configured: string | undefined,
  env: Record<string, string | undefined>,
  envName: string,
  fallback: () => string,
): string {
  const fromEnv = env[envName]
  const selected = configured ?? (fromEnv !== undefined && fromEnv.trim().length > 0 ? fromEnv : fallback())
  const subject = configured === undefined ? envName : 'configured Harness root'
  return normalizeRoot(selected, subject)
}

/**
 * Validate and normalize one selected path.
 * @param selected - explicit or environment-provided path.
 * @param subject - user-facing name of the path source.
 * @returns the expanded absolute path.
 * @throws {HomePathError} when the path is blank, contains a NUL byte, or uses an unsupported named-user tilde form.
 */
function normalizeRoot(selected: string, subject: string): string {
  if (selected.trim().length === 0) {
    throw new HomePathError(`${subject} must not be blank; use an absolute path, a relative path, or a path beginning with ~.`)
  }
  if (selected.includes('\0')) {
    throw new HomePathError(`${subject} must not contain a NUL byte.`)
  }
  if (selected.startsWith('~') && selected !== '~' && !selected.startsWith('~/') && !selected.startsWith('~\\')) {
    throw new HomePathError(`${subject} uses an unsupported named-user tilde form; use ~ for the current user or an explicit path.`)
  }
  return resolve(expandHomePath(selected))
}

/** Whether a path itself exists; permission and other failures do not masquerade as absence. */
function pathExists(path: string): boolean {
  try {
    statSync(path)
    return true
  } catch (error) {
    const code = (error as NodeJS.ErrnoException).code
    return code !== 'ENOENT' && code !== 'ENOTDIR'
  }
}

/** Whether a path resolves to a directory. */
function isDirectory(path: string): boolean {
  try {
    return statSync(path).isDirectory()
  } catch (_inaccessible) {
    /* An unreadable legacy directory is not selected as a migration fallback. */
    return false
  }
}

/**
 * Resolve one user-data root's symbolic display form.
 * @param resolvedRoot - absolute path returned by the matching resolver.
 * @param defaultRoot - absolute default root whose symbolic label applies to a match.
 * @param defaultLabel - symbolic label for the default root.
 * @param envName - environment variable name that labels any other root.
 * @returns the symbolic label.
 */
function rootDisplay(resolvedRoot: string, defaultRoot: string, defaultLabel: string, envName: string): string {
  return resolvedRoot === resolve(defaultRoot) ? defaultLabel : `$${envName}`
}

/**
 * Resolve the single-root Harness home and report how it was selected.
 *
 * Precedence, highest first: an explicit configured path, `CRYPTO_HOME`,
 * `DSH_HOME`, the current default directory, then an existing legacy default
 * directory when the current default is absent. Blank environment values are
 * unset. The selected path is tilde-expanded and normalized to an absolute path.
 * @param configured - explicit harness-home override, which has highest precedence.
 * @param env - environment mapping used to read `CRYPTO_HOME` and `DSH_HOME`.
 * @param homeDirectory - operating-system home directory used for the defaults; defaults to the current user's home.
 * @returns the selected path and whether it came from an explicit value, an environment variable,
 *   the current default, or the legacy default.
 * @throws {HomePathError} when the selected value is not a usable path.
 */
export function resolveHarnessHome(
  configured?: string,
  env: Record<string, string | undefined> = process.env,
  homeDirectory: string = homedir(),
): HarnessHomeResolution {
  if (configured !== undefined) {
    return { kind: 'configured', path: normalizeRoot(configured, 'configured Harness home') }
  }
  const selected = readBrandEnv(env, 'HOME')
  if (selected !== undefined) {
    return {
      kind: 'environment',
      path: normalizeRoot(selected.value, selected.name),
      envName: selected.name,
    }
  }
  const current = resolve(defaultHarnessHome(homeDirectory))
  const legacy = resolve(join(homeDirectory, LEGACY_DSH_HOME_DIR_NAME))
  if (!pathExists(current) && isDirectory(legacy)) {
    return { kind: 'legacy-default', path: legacy, defaultPath: current }
  }
  return { kind: 'default', path: current }
}

/**
 * Return the one-line migration notice for a legacy-default home resolution.
 * @param resolution - result from {@link resolveHarnessHome}.
 * @returns the notice including actual source and destination paths with a trailing newline,
 *   or undefined when no migration fallback is active.
 */
export function harnessHomeMigrationNotice(resolution: HarnessHomeResolution): string | undefined {
  if (resolution.kind !== 'legacy-default') return undefined
  return `${BRAND.displayName}: using legacy data directory ${JSON.stringify(resolution.path)}; `
    + `move its contents to ${JSON.stringify(resolution.defaultPath)} or set ${CRYPTO_HOME_ENV} to choose a permanent location.\n`
}

/**
 * Resolve the single-root Harness home using the current and compatibility rules.
 * @param configured - explicit harness-home override, which has highest precedence.
 * @param env - environment mapping used to read `CRYPTO_HOME` and `DSH_HOME`.
 * @param homeDirectory - operating-system home directory used for defaults.
 * @returns the normalized absolute Harness home path.
 * @throws {HomePathError} when the selected value is not a usable path.
 */
export function resolveDshHome(
  configured?: string,
  env: Record<string, string | undefined> = process.env,
  homeDirectory: string = homedir(),
): string {
  return resolveHarnessHome(configured, env, homeDirectory).path
}

/**
 * Resolve the shared agent configuration root.
 *
 * Precedence, highest first: an explicit configured path, `$DSH_AGENTS_HOME`,
 * then `~/.agents`. The root holds configuration shared with other agent tools,
 * so it stays independent of the Harness home. An empty or
 * whitespace-only `$DSH_AGENTS_HOME` is treated as unset, so a blank override
 * never resolves the root to the current working directory.
 * @param configured - explicit shared-root override, which has highest precedence.
 * @param env - environment mapping used to read `DSH_AGENTS_HOME`.
 * @returns the normalized absolute shared agent configuration root.
 * @throws {HomePathError} when the selected value is not a usable path.
 */
export function resolveAgentsHome(configured?: string, env: Record<string, string | undefined> = process.env): string {
  return resolveRoot(configured, env, AGENTS_HOME_ENV, defaultAgentsHome)
}

/**
 * Join path segments onto the resolved Harness home. It addresses the
 * existing top-level entries; a new path uses {@link dshPath} with its category.
 * @param segments - path segments appended to the Harness home; an empty list returns the home itself.
 * @returns the normalized absolute joined path.
 */
export function dshHomePath(...segments: string[]): string {
  return join(resolveDshHome(), ...segments)
}

/**
 * Join path segments onto the resolved Harness home's `cache` directory without creating it; no arguments returns the directory itself.
 * @param optionsOrSegment - explicit home override, or the first path segment; omission uses the default home resolution.
 * @param segments - additional path segments after the first child, if any.
 * @returns the normalized absolute cache path.
 */
export function dshCachePath(optionsOrSegment: { dshHome?: string } | string = {}, ...segments: string[]): string {
  if (typeof optionsOrSegment === 'string') return dshPath('cache', optionsOrSegment, ...segments)
  return dshPath({ category: 'cache', dshHome: optionsOrSegment.dshHome }, ...segments)
}

/**
 * Category directory under the Harness home, named after the XDG Base Directory
 * kinds. A new file kept under `$CRYPTO_HOME` belongs to exactly one category, and
 * the category directory name equals the category. Existing top-level entries,
 * such as `sessions/`, `profiles/`, and `.credentials.yaml`, keep their current
 * locations; the [home path categories proposal](../../../../.agents/notes/proposed/architecture/2026-11-04-dsh-home-path-categories.md)
 * lists every path and its category:
 *
 * - `config`: files a person writes or edits to configure the harness.
 * - `data`: durable records whose loss loses user work, sign-ins, or installed
 *   software, such as Sessions, profiles, attachments, credentials, and runtimes.
 * - `state`: records that persist across runs but whose loss only resets
 *   history or derived indexes, such as logs, upload indexes, and ids.
 * - `cache`: content that can be rebuilt or downloaded again.
 * - `backup`: backup archives the harness writes; deleting them never affects
 *   a running harness or the records they copy.
 */
export type DshHomeCategory = 'config' | 'data' | 'state' | 'cache' | 'backup'

/** A category directory under an explicitly configured Harness home. */
export interface DshPathLocation {
  /** Category directory to join under. */
  category: DshHomeCategory
  /**
   * Explicit harness-home override, resolved by {@link resolveDshHome}; omission uses
   * `CRYPTO_HOME`, then `DSH_HOME`, then the default or legacy default.
   */
  dshHome?: string | undefined
}

/**
 * Join path segments onto one category directory of the Harness home without
 * creating it. An owner passes its own directory name, normally its package
 * name without the `@deepseek-ai/dsh-` prefix, as the first segment.
 * @param location - category under the resolved home, or a category with an explicit home override.
 * @param segments - path segments appended to the category directory; an empty list returns the directory itself.
 * @returns the normalized absolute path.
 */
export function dshPath(location: DshHomeCategory | DshPathLocation, ...segments: string[]): string {
  const { category, dshHome } = typeof location === 'string' ? { category: location, dshHome: undefined } : location
  return join(resolveDshHome(dshHome), category, ...segments)
}

/**
 * Describe a resolved harness home symbolically for user-facing display.
 *
 * It never returns an absolute machine path: the current default is labelled
 * by {@link DEFAULT_DSH_HOME_DISPLAY}, an environment-selected home uses its
 * variable name, and an unlabelled configured path uses `$CRYPTO_HOME`.
 * @param resolvedHome - the absolute path returned by {@link resolveDshHome}.
 * @param env - environment mapping used to identify the selected environment variable.
 * @param homeDirectory - operating-system home directory used to recognize the defaults.
 * @returns a symbolic default or environment label.
 */
export function dshHomeDisplay(
  resolvedHome: string,
  env: Record<string, string | undefined> = process.env,
  homeDirectory: string = homedir(),
): string {
  const normalized = resolve(resolvedHome)
  const current = resolve(defaultHarnessHome(homeDirectory))
  if (normalized === current) return DEFAULT_DSH_HOME_DISPLAY
  const selected = readBrandEnv(env, 'HOME')
  const legacy = resolve(join(homeDirectory, LEGACY_DSH_HOME_DIR_NAME))
  if (normalized === legacy && selected?.name === DSH_HOME_ENV) return LEGACY_DSH_HOME_DISPLAY
  if (normalized === legacy && selected === undefined && !pathExists(current)) return LEGACY_DSH_HOME_DISPLAY
  if (selected !== undefined && normalizeRoot(selected.value, selected.name) === normalized) return `$${selected.name}`
  return `$${CRYPTO_HOME_ENV}`
}

/**
 * Describe a resolved shared agent configuration root symbolically for user-facing display.
 *
 * It never returns an absolute machine path: the default root is labelled
 * `~/.agents`, and any configured root is labelled `$DSH_AGENTS_HOME`.
 * @param resolvedHome - the absolute path returned by {@link resolveAgentsHome}.
 * @returns `~/.agents` for the default root, otherwise `$DSH_AGENTS_HOME`.
 */
export function agentsHomeDisplay(resolvedHome: string): string {
  return rootDisplay(resolvedHome, defaultAgentsHome(), DEFAULT_AGENTS_HOME_DISPLAY, AGENTS_HOME_ENV)
}
