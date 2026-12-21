/** Bundled cryptanalysis skill discovery and loading from replaceable package assets. @module */

import { readdir, readFile } from 'node:fs/promises'
import { isAbsolute, join, sep } from 'node:path'
import { fileURLToPath } from 'node:url'
import type { Context } from '@deepseek-ai/cordis'
import { HarnessError } from '@deepseek-ai/dsh-error'
import { BUNDLED_SKILL_RANK, isSkillName, type SkillCandidate, type SkillInvocationPolicy } from '@deepseek-ai/dsh-skill'
import z from '@deepseek-ai/schemastery'
import { parse as parseYaml } from 'yaml'

/** Stable Cordis plugin name. */
export const name = 'skill-cryptanalysis'

/** Skill registry consumed by the bundled provider. */
export const inject = ['skills']

/** Configuration for cryptanalysis skill discovery. */
export interface Config {
  /**
   * Absolute directory whose direct child directories each contain one `SKILL.md`. Omit to use the assets packaged with
   * this plugin.
   */
  assetRoot?: string
}

/** Validated cryptanalysis skill configuration. */
export const Config: z<Config> = z.object({
  assetRoot: z.string().min(1),
})

/** Invalid cryptanalysis skill configuration or packaged skill content. */
class CryptanalysisSkillError extends HarnessError {
  constructor(message: string, code: 'CRYPTANALYSIS_INVALID_CONFIG' | 'CRYPTANALYSIS_INVALID_SKILL' = 'CRYPTANALYSIS_INVALID_SKILL') {
    super(message, code)
    this.name = 'CryptanalysisSkillError'
  }
}

interface ParsedSkill {
  readonly name: string
  readonly description: string
  readonly whenToUse?: string
  readonly invocation: SkillInvocationPolicy
  readonly metadata?: Readonly<Record<string, unknown>>
  readonly content: string
}

type SkillRead =
  | { readonly kind: 'loaded'; readonly skill: ParsedSkill }
  | { readonly kind: 'failed'; readonly error: unknown; readonly persistent: boolean }

const PROVIDER = 'dsh-cryptanalysis'
const SKILL_FILE = 'SKILL.md'

function persistentReadFailure(error: unknown): boolean {
  const code = error instanceof Error && 'code' in error ? error.code : undefined
  return code === 'ENOENT' || code === 'ENOTDIR'
}

function failureText(error: unknown): string {
  return error instanceof Error ? error.message : String(error)
}

function optionalString(data: Record<string, unknown>, key: string): string | undefined {
  const value = data[key]
  return typeof value === 'string' && value.length > 0 ? value : undefined
}

function frontmatterBoolean(data: Record<string, unknown>, key: string): boolean | undefined {
  if (!Object.hasOwn(data, key)) return undefined
  const value = data[key]
  if (typeof value === 'boolean') return value
  if (value === 1 || value === '1') return true
  if (value === 0 || value === '0') return false
  if (typeof value === 'string') {
    switch (value.toLowerCase()) {
      case 'true':
      case 'yes':
      case 'on':
        return true
      case 'false':
      case 'no':
      case 'off':
        return false
    }
  }
  throw new CryptanalysisSkillError(`frontmatter field "${key}" must be a boolean`)
}

function rejectLegacyInvocationKey(data: Record<string, unknown>, legacy: string, canonical: string): void {
  if (Object.hasOwn(data, legacy)) {
    throw new CryptanalysisSkillError(`frontmatter field "${legacy}" is unsupported; use "${canonical}"`)
  }
}

function invocationPolicy(data: Record<string, unknown>): SkillInvocationPolicy {
  rejectLegacyInvocationKey(data, 'disableModelInvocation', 'disable-model-invocation')
  rejectLegacyInvocationKey(data, 'modelInvocable', 'disable-model-invocation')
  rejectLegacyInvocationKey(data, 'userInvocable', 'user-invocable')
  return {
    modelInvocable: frontmatterBoolean(data, 'disable-model-invocation') !== true,
    userInvocable: frontmatterBoolean(data, 'user-invocable') !== false,
  }
}

function parseSkill(raw: string, expectedName: string, path: string): ParsedSkill {
  const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---(?:\r?\n|$)/u.exec(raw)
  if (frontmatter?.[1] === undefined) throw new CryptanalysisSkillError(`${path} has no YAML frontmatter`)
  const parsed: unknown = parseYaml(frontmatter[1])
  if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
    throw new CryptanalysisSkillError(`${path} metadata must be a YAML object`)
  }
  const metadata = parsed as Record<string, unknown>
  const skillName = optionalString(metadata, 'name')
  const description = optionalString(metadata, 'description')
  if (skillName === undefined || description === undefined) {
    throw new CryptanalysisSkillError(`${path} frontmatter requires name and description`)
  }
  if (!isSkillName(skillName)) throw new CryptanalysisSkillError(`${path} has invalid skill name "${skillName}"`)
  if (skillName !== expectedName) {
    throw new CryptanalysisSkillError(`${path} skill name "${skillName}" must match its directory name "${expectedName}"`)
  }
  const rawMetadata = metadata.metadata
  const extraMetadata = typeof rawMetadata === 'object' && rawMetadata !== null && !Array.isArray(rawMetadata)
    ? rawMetadata as Readonly<Record<string, unknown>>
    : undefined
  const whenToUse = optionalString(metadata, 'whenToUse')
  return {
    name: skillName,
    description,
    ...whenToUse === undefined ? {} : { whenToUse },
    invocation: invocationPolicy(metadata),
    ...extraMetadata === undefined ? {} : { metadata: extraMetadata },
    content: raw.slice(frontmatter[0].length).trim(),
  }
}

/**
 * Register the packaged cryptanalysis skill provider. Every direct directory under `assetRoot` is discoverable when it
 * contains a valid `SKILL.md`; the frontmatter name must match that directory. Invalid or unreadable entries are omitted
 * with one warning per distinct failure, while transient filesystem failures make discovery incomplete.
 * @param ctx - Context carrying the skill registry.
 * @param config - Resolved configuration; omission uses the assets packaged with this plugin.
 * @throws {CryptanalysisSkillError} When `assetRoot` is not an absolute path.
 */
export function apply(ctx: Context, config: Config = {}): void {
  const assetRoot = config.assetRoot ?? fileURLToPath(new URL('../assets/', import.meta.url))
  if (!isAbsolute(assetRoot) || assetRoot.includes('\0')) {
    throw new CryptanalysisSkillError(
      'skill-cryptanalysis: assetRoot must be an absolute directory without NUL bytes',
      'CRYPTANALYSIS_INVALID_CONFIG',
    )
  }
  const reportedFailures = new Map<string, string>()

  function failed(path: string, error: unknown, persistent: boolean): SkillRead {
    const failure = failureText(error)
    if (reportedFailures.get(path) !== failure) {
      reportedFailures.set(path, failure)
      ctx.logger.warn(`skill-cryptanalysis: ${path} is unavailable: ${failure}`)
    }
    return { kind: 'failed', error, persistent }
  }

  async function readSkill(skillName: string, signal?: AbortSignal): Promise<SkillRead> {
    const path = join(assetRoot, skillName, SKILL_FILE)
    let raw: string
    try {
      raw = await readFile(path, { encoding: 'utf8', ...signal === undefined ? {} : { signal } })
    } catch (error) {
      if (signal?.aborted === true) throw error
      return failed(path, error, persistentReadFailure(error))
    }
    try {
      const skill = parseSkill(raw, skillName, path)
      reportedFailures.delete(path)
      return { kind: 'loaded', skill }
    } catch (error) {
      return failed(path, error, true)
    }
  }

  ctx.skills.registerProvider(control => ({
    name: PROVIDER,
    async list(options) {
      options.signal?.throwIfAborted()
      let entries
      try {
        entries = await readdir(assetRoot, { withFileTypes: true })
      } catch (error) {
        if (options.signal?.aborted === true) throw error
        if (persistentReadFailure(error)) {
          ctx.logger.warn(`skill-cryptanalysis: assetRoot "${assetRoot}" is unavailable: ${failureText(error)}`)
          return { candidates: [], complete: true }
        }
        ctx.logger.warn(`skill-cryptanalysis: cannot list assetRoot "${assetRoot}": ${failureText(error)}`)
        return { candidates: [], complete: false }
      }
      options.signal?.throwIfAborted()
      const directories = entries
        .filter(entry => entry.isDirectory())
        .map(entry => entry.name)
        .sort()
      const reads = await Promise.all(directories.map(async skillName => ({
        skillName,
        read: await readSkill(skillName, options.signal),
      })))
      const candidates: SkillCandidate[] = []
      for (const { skillName, read } of reads) {
        if (read.kind === 'failed') continue
        const directory = join(assetRoot, skillName)
        candidates.push({
          name: read.skill.name,
          description: read.skill.description,
          ...read.skill.whenToUse === undefined ? {} : { whenToUse: read.skill.whenToUse },
          invocation: read.skill.invocation,
          provider: PROVIDER,
          source: 'bundled',
          rank: BUNDLED_SKILL_RANK,
          resourceBase: { kind: 'directory', path: directory.split(sep).join('/') },
          locator: join(directory, SKILL_FILE),
          path: join(directory, SKILL_FILE),
          ...read.skill.metadata === undefined ? {} : { metadata: read.skill.metadata },
        })
      }
      return { candidates, complete: reads.every(({ read }) => read.kind === 'loaded' || read.persistent) }
    },
    async get(candidate, options) {
      const { rank: _rank, locator: _locator, ...summary } = candidate
      const read = await readSkill(candidate.name, options.signal)
      if (read.kind === 'failed') {
        if (!read.persistent) throw read.error
        control.invalidate()
        return undefined
      }
      return { ...summary, name: read.skill.name, description: read.skill.description, content: read.skill.content }
    },
  }))
}
