/**
 * Audit user-visible brand surfaces for legacy product, CLI, and path copy.
 *
 * The default mode compares current findings with the reviewed baseline and
 * fails on new non-allowlisted mentions. `--strict` fails while any
 * non-allowlisted mention remains, and `--report` prints the full inventory.
 */

import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { existsSync, lstatSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import ts from 'typescript'

const REPO_ROOT = resolve(import.meta.dirname, '..')

/** Repository-relative path of the reviewed brand-surface baseline. */
export const BRAND_BASELINE_PATH = 'scripts/brand-surfaces.baseline.json'

/** Categories of files whose content can present the product to users. */
export type BrandSurfaceCategory =
  | 'cli-source'
  | 'web-app'
  | 'client-ui'
  | 'model-tool-descriptions'
  | 'user-docs'
  | 'package-metadata'

const CATEGORY_ORDER: readonly BrandSurfaceCategory[] = Object.freeze([
  'cli-source',
  'web-app',
  'client-ui',
  'model-tool-descriptions',
  'user-docs',
  'package-metadata',
])

/** Legacy brand rules reported by the audit. */
export type BrandAuditRule =
  | 'deepseek-harness'
  | 'deepseek'
  | 'legacy-dsh-label'
  | 'legacy-cli-command'
  | 'legacy-cli-path'
  | 'legacy-env-display'

const RULE_ORDER: readonly BrandAuditRule[] = Object.freeze([
  'deepseek-harness',
  'deepseek',
  'legacy-dsh-label',
  'legacy-cli-command',
  'legacy-cli-path',
  'legacy-env-display',
])

/** One non-allowlisted legacy mention in a scanned surface file. */
export interface BrandFinding {
  /** Repository-relative path with forward slashes. */
  readonly file: string
  /** Surface category that owns the file. */
  readonly category: BrandSurfaceCategory
  /** Legacy term rule matched at this location. */
  readonly rule: BrandAuditRule
  /** One-based source line. */
  readonly line: number
  /** Short normalized text around the match. */
  readonly excerpt: string
  /** Matched-text fingerprint used to compare reviewed occurrences without line numbers. */
  readonly fingerprint: string
}

/** A path and the reason its legacy mentions are intentionally exempt. */
export interface BrandAllowlistEntry {
  /** Repository-relative path or narrow glob with forward slashes. */
  readonly path: string
  /** Why matching files do not represent current user-visible product copy. */
  readonly reason: string
}

/** A textual allowance that masks technical identifiers and upstream attribution. */
export interface BrandContentAllowance {
  /** Stable identifier for reports and tests. */
  readonly id: string
  /** Pattern whose matched text is not a legacy brand mention. */
  readonly pattern: RegExp
  /** Why the matching text remains valid. */
  readonly reason: string
}

/**
 * Narrow path exemptions for files that must retain upstream or test text.
 *
 * A file-wide entry is appropriate only when the path itself defines the
 * historical, provider, generated, or test-data role that makes every match
 * exempt. New product surfaces do not belong here.
 */
export const BRAND_SURFACE_ALLOWLIST: readonly BrandAllowlistEntry[] = Object.freeze([
  { path: 'LICENSE', reason: 'Upstream MIT license and copyright attribution.' },
  { path: 'THIRD_PARTY_NOTICES.md', reason: 'Generated third-party license notices and attribution.' },
  { path: '.agents/notes/archived/**', reason: 'Frozen historical Agent Notes are not rewritten.' },
  { path: '**/tests/**', reason: 'Test code may quote legacy names as behavioral or compatibility data.' },
  { path: '**/__tests__/**', reason: 'Test code may quote legacy names as behavioral or compatibility data.' },
  { path: '**/fixtures/**', reason: 'Fixture data records historical inputs and expected outputs.' },
  { path: '**/testdata/**', reason: 'Test data records historical inputs and expected outputs.' },
  { path: '**/*.snap', reason: 'Recorded snapshots preserve historical test output.' },
  { path: '**/lib/**', reason: 'Compiled library output is generated from reviewed source.' },
  { path: '**/dist/**', reason: 'Bundled output is generated from reviewed source.' },
  { path: 'website/.generated/**', reason: 'Projected website pages are generated from docs source.' },
  { path: 'website/.cache/**', reason: 'Website cache output is generated build state.' },
  { path: 'website/.dist/**', reason: 'Website distribution output is generated build state.' },
  { path: 'docs/brand-surface-inventory.md', reason: 'The inventory names legacy terms as audit data and replacement targets.' },
  { path: 'docs/brand-surface-inventory.zh.md', reason: 'The Chinese inventory names legacy terms as audit data and replacement targets.' },
  { path: 'packages/llm/llm-deepseek/**', reason: 'The retained upstream model-provider package is identified by its provider name.' },
  { path: 'packages/llm/deepseek-llm-api-extensions/**', reason: 'The retained provider extension package is identified by its provider name.' },
  { path: 'packages/experimental/speech-to-text-deepseek/**', reason: 'The retained upstream speech provider is identified by its provider name.' },
  { path: 'packages/experimental/text-to-speech-deepseek/**', reason: 'The retained upstream speech provider is identified by its provider name.' },
  { path: 'packages/client/ui-primitives/src/client/code-file-icon-artwork.manifest.json', reason: 'Internal artwork provenance records the upstream design owner and is not rendered in the product.' },
  { path: 'packages/client/ui-settings-web-search/src/client/locales.ts', reason: 'Only the retained DeepSeek web-search and fetch provider labels truthfully identify selectable external services.' },
  { path: 'packages/llm/llm-deepseek-account/README.md', reason: 'Retained DeepSeek account provider documentation; DeepSeek names the optional upstream account service.' },
  { path: 'packages/llm/llm-deepseek-account/README.zh.md', reason: 'Retained DeepSeek account provider documentation; DeepSeek names the optional upstream account service.' },
  { path: 'packages/llm/llm-deepseek-account/package.json', reason: 'Retained DeepSeek account provider package metadata; DeepSeek names the optional upstream account service.' },
  { path: 'packages/llm/llm-deepseek-api-key/README.md', reason: 'Retained DeepSeek API-key provider documentation; DeepSeek names the optional upstream API service.' },
  { path: 'packages/llm/llm-deepseek-api-key/README.zh.md', reason: 'Retained DeepSeek API-key provider documentation; DeepSeek names the optional upstream API service.' },
  { path: 'packages/llm/llm-deepseek-api-key/package.json', reason: 'Retained DeepSeek API-key provider package metadata; DeepSeek names the optional upstream API service.' },
  { path: 'packages/llm/plugin-package-inventory-deepseek/README.md', reason: 'Retained official DeepSeek request metadata provider documentation.' },
  { path: 'packages/llm/plugin-package-inventory-deepseek/README.zh.md', reason: 'Retained official DeepSeek request metadata provider documentation.' },
  { path: 'packages/llm/plugin-package-inventory-deepseek/package.json', reason: 'Retained official DeepSeek request metadata provider package metadata.' },
  { path: 'packages/account/deepseek-account/README.md', reason: 'Retained DeepSeek account provider documentation; DeepSeek names the optional upstream account service.' },
  { path: 'packages/account/deepseek-account/README.zh.md', reason: 'Retained DeepSeek account provider documentation; DeepSeek names the optional upstream account service.' },
  { path: 'packages/account/deepseek-account/package.json', reason: 'Retained DeepSeek account provider package metadata; DeepSeek names the optional upstream account service.' },
  { path: 'packages/account/deepseek-auth/README.md', reason: 'Retained DeepSeek request authentication provider documentation; DeepSeek names the optional upstream API service.' },
  { path: 'packages/account/deepseek-auth/README.zh.md', reason: 'Retained DeepSeek request authentication provider documentation; DeepSeek names the optional upstream API service.' },
  { path: 'packages/account/deepseek-auth/package.json', reason: 'Retained DeepSeek request authentication provider package metadata; DeepSeek names the optional upstream API service.' },
  { path: 'packages/account/deepseek-chat-import/README.md', reason: 'Retained DeepSeek chat-import provider documentation; DeepSeek names the optional upstream chat service and export source.' },
  { path: 'packages/account/deepseek-chat-import/README.zh.md', reason: 'Retained DeepSeek chat-import provider documentation; DeepSeek names the optional upstream chat service and export source.' },
  { path: 'packages/account/deepseek-chat-import/package.json', reason: 'Retained DeepSeek chat-import provider package metadata; DeepSeek names the optional upstream chat service.' },
  { path: 'packages/web/web-deepseek-api/README.md', reason: 'Retained DeepSeek Search and Fetch API provider documentation; DeepSeek names the optional upstream API service.' },
  { path: 'packages/web/web-deepseek-api/README.zh.md', reason: 'Retained DeepSeek Search and Fetch API provider documentation; DeepSeek names the optional upstream API service.' },
  { path: 'packages/web/web-deepseek-api/package.json', reason: 'Retained DeepSeek Search and Fetch API provider package metadata; DeepSeek names the optional upstream API service.' },
  { path: 'packages/web/web-search-deepseek/README.md', reason: 'Retained DeepSeek native search provider documentation; DeepSeek names the optional upstream business and API.' },
  { path: 'packages/web/web-search-deepseek/README.zh.md', reason: 'Retained DeepSeek native search provider documentation; DeepSeek names the optional upstream business and API.' },
  { path: 'packages/web/web-search-deepseek/package.json', reason: 'Retained DeepSeek native search provider package metadata; DeepSeek names the optional upstream business and API.' },
  { path: 'packages/session/session-log-deepseek/README.md', reason: 'Retained official DeepSeek request metadata provider documentation.' },
  { path: 'packages/session/session-log-deepseek/README.zh.md', reason: 'Retained official DeepSeek request metadata provider documentation.' },
  { path: 'packages/session/session-log-deepseek/package.json', reason: 'Retained official DeepSeek request metadata provider package metadata.' },
  { path: 'packages/experimental/read-aloud-bundle/README.md', reason: 'Retained DeepSeek cloud speech provider bundle documentation.' },
  { path: 'packages/experimental/read-aloud-bundle/README.zh.md', reason: 'Retained DeepSeek cloud speech provider bundle documentation.' },
  { path: 'packages/experimental/read-aloud-bundle/package.json', reason: 'Retained DeepSeek cloud speech provider bundle package metadata.' },
  { path: 'packages/experimental/voice-input-bundle/README.md', reason: 'Retained DeepSeek cloud speech provider bundle documentation.' },
  { path: 'packages/experimental/voice-input-bundle/README.zh.md', reason: 'Retained DeepSeek cloud speech provider bundle documentation.' },
  { path: 'packages/experimental/voice-input-bundle/package.json', reason: 'Retained DeepSeek cloud speech provider bundle package metadata.' },
  { path: 'packages/experimental/client-ui-voice-input/README.md', reason: 'Retained DeepSeek cloud speech provider UI documentation; DeepSeek names the optional upstream service.' },
  { path: 'packages/experimental/client-ui-voice-input/README.zh.md', reason: 'Retained DeepSeek cloud speech provider UI documentation; DeepSeek names the optional upstream service.' },
  { path: 'packages/experimental/client-ui-read-aloud/README.md', reason: 'Retained DeepSeek cloud speech provider UI documentation; DeepSeek names the optional upstream service.' },
  { path: 'packages/experimental/client-ui-read-aloud/README.zh.md', reason: 'Retained DeepSeek cloud speech provider UI documentation; DeepSeek names the optional upstream service.' },
  { path: 'packages/experimental/speech-to-text/README.md', reason: 'Retained DeepSeek speech-to-text provider readiness documentation; DeepSeek names the optional upstream service.' },
  { path: 'packages/experimental/speech-to-text/README.zh.md', reason: 'Retained DeepSeek speech-to-text provider readiness documentation; DeepSeek names the optional upstream service.' },
  { path: 'packages/client/ui-settings-models/README.md', reason: 'DeepSeek model provider settings documentation; DeepSeek names the optional upstream provider and account.' },
  { path: 'packages/client/ui-settings-models/README.zh.md', reason: 'DeepSeek model provider settings documentation; DeepSeek names the optional upstream provider and account.' },
  { path: 'packages/client/ui-model-selection/README.md', reason: 'DeepSeek model provider selection documentation; DeepSeek names the optional upstream provider and account.' },
  { path: 'packages/client/ui-model-selection/README.zh.md', reason: 'DeepSeek model provider selection documentation; DeepSeek names the optional upstream provider and account.' },
  { path: 'packages/client/ui-settings-web-search/README.md', reason: 'DeepSeek web-search provider settings documentation; DeepSeek names selectable optional upstream provider labels.' },
  { path: 'packages/client/ui-settings-web-search/README.zh.md', reason: 'DeepSeek web-search provider settings documentation; DeepSeek names selectable optional upstream provider labels.' },
  { path: 'docs/user/guide/providers.md', reason: 'Model provider configuration guide; DeepSeek names the retained optional upstream model provider, account, and API.' },
  { path: 'docs/user/guide/providers.zh.md', reason: 'Model provider configuration guide; DeepSeek names the retained optional upstream model provider, account, and API.' },
  { path: 'docs/user/guide/deepseek-chat-import.md', reason: 'Retained DeepSeek chat-import feature guide; DeepSeek names the optional upstream chat service and export source.' },
  { path: 'docs/user/guide/deepseek-chat-import.zh.md', reason: 'Retained DeepSeek chat-import feature guide; DeepSeek names the optional upstream chat service and export source.' },
  { path: 'packages/context/latest-reminder/README.md', reason: 'Retained DeepSeek chat application reminder wire-format documentation.' },
  { path: 'packages/context/latest-reminder/README.zh.md', reason: 'Retained DeepSeek chat application reminder wire-format documentation.' },
  { path: 'packages/context/latest-reminder/package.json', reason: 'Retained DeepSeek chat application reminder wire-format package metadata.' },
  { path: 'packages/fs/fs-patch/README.md', reason: 'Records upstream DeepSeek MIT license attribution alongside OpenAI Apache-2.0 terms.' },
  { path: 'packages/fs/fs-patch/README.zh.md', reason: 'Records upstream DeepSeek MIT license attribution alongside OpenAI Apache-2.0 terms.' },
  { path: 'packages/experimental/skill-badge/README.md', reason: 'Bundled upstream attribution-badge provider documents and ships the official powered-by-DSH badge asset.' },
  { path: 'packages/experimental/skill-badge/README.zh.md', reason: 'Bundled upstream attribution-badge provider documents and ships the official powered-by-DSH badge asset.' },
  { path: 'packages/experimental/skill-badge/package.json', reason: 'Bundled upstream attribution-badge provider package metadata identifies the official powered-by-DSH badge asset.' },
  { path: 'packages/experimental/badge-skill-bundle/README.md', reason: 'Bundled upstream attribution-badge provider documents the official powered-by-DSH badge asset.' },
  { path: 'packages/experimental/badge-skill-bundle/README.zh.md', reason: 'Bundled upstream attribution-badge provider documents the official powered-by-DSH badge asset.' },
  { path: 'packages/experimental/badge-skill-bundle/package.json', reason: 'Bundled upstream attribution-badge provider package metadata identifies the official powered-by-DSH badge asset.' },
])

/**
 * Textual exemptions for upstream attribution and retained technical names.
 *
 * These allowances match only the named technical form, not arbitrary prose
 * that happens to mention the same company.
 */
export const BRAND_CONTENT_ALLOWANCES: readonly BrandContentAllowance[] = Object.freeze([
  {
    id: 'upstream-attribution',
    pattern: /\bbuilt on (?:\*\*|__|`)?(?:\[DeepSeek Harness\]\([^)]+\)|DeepSeek Harness)(?:\*\*|__|`)?/giu,
    reason: 'The upstream attribution phrase is permitted in product documentation.',
  },
  {
    id: 'upstream-repository',
    pattern: /\bhttps?:\/\/github\.com\/deepseek-ai\/deepseek-harness(?:[/?#][^\s`"'<>)\]]*)?/giu,
    reason: 'Links to the upstream repository record provenance.',
  },
  {
    id: 'internal-package-scope',
    pattern: /@deepseek-ai\/[A-Za-z0-9._/-]+/gu,
    reason: 'The @deepseek-ai npm scope remains an internal package identifier.',
  },
  {
    id: 'provider-environment',
    pattern: /\bDEEPSEEK_[A-Z0-9_]+\b/gu,
    reason: 'DEEPSEEK_* names the retained upstream provider environment.',
  },
  {
    id: 'provider-endpoint',
    pattern: /\b(?:https?:\/\/)?(?:[\w-]+\.)*deepseek\.com\b(?::\d+)?(?:\/[^\s`"')>]*)?/giu,
    reason: 'deepseek.com hostnames name the retained upstream provider endpoint.',
  },
])

/** One file included in the scanned corpus. */
export interface BrandScannedFile {
  /** Repository-relative path with forward slashes. */
  readonly file: string
  /** Surface category that owns the file. */
  readonly category: BrandSurfaceCategory
}

/** Result of scanning the repository's user-visible brand surfaces. */
export interface BrandSurfaceScan {
  /** Every non-allowlisted surface file that was read. */
  readonly scannedFiles: readonly BrandScannedFile[]
  /** Number of surface candidates skipped by explicit path allowances. */
  readonly allowlistedFiles: number
  /** All non-allowlisted legacy mentions in scanned order. */
  readonly findings: readonly BrandFinding[]
}

/** One aggregate occurrence recorded in the reviewed baseline. */
export interface BrandBaselineEntry {
  /** Legacy rule that matched. */
  readonly rule: BrandAuditRule
  /** Stable matched-text fingerprint. */
  readonly fingerprint: string
  /** Number of identical file/rule/fingerprint occurrences. */
  readonly count: number
}

/** JSON baseline of reviewed legacy mentions, keyed by repository path. */
export interface BrandSurfaceBaseline {
  /** Baseline format version. */
  readonly version: 1
  /** Per-file aggregate entries sorted by rule and fingerprint. */
  readonly files: Readonly<Record<string, readonly BrandBaselineEntry[]>>
}

/** One baseline entry that no longer matches a current finding. */
export interface BrandStaleBaselineEntry extends BrandBaselineEntry {
  /** Repository-relative path that owned the stale entry. */
  readonly file: string
}

/** Comparison between current findings and the reviewed baseline. */
export interface BrandBaselineComparison {
  /** Current findings that consume a baseline entry. */
  readonly recorded: readonly BrandFinding[]
  /** Current findings with no baseline allowance. */
  readonly added: readonly BrandFinding[]
  /** Baseline entries that no longer match any current finding. */
  readonly stale: readonly BrandStaleBaselineEntry[]
}

/** CLI operation selected for one audit run. */
export type BrandAuditMode = 'check' | 'report' | 'strict'

/** Parsed command-line options for the audit. */
export interface BrandAuditOptions {
  /** Audit mode; defaults to the baseline-aware check. */
  readonly mode: BrandAuditMode
  /** Remove stale baseline entries after proving no new finding exists. */
  readonly prune: boolean
}

/** One legacy mention found inside an extracted text segment. */
export interface BrandMention {
  /** Legacy rule that matched. */
  readonly rule: BrandAuditRule
  /** One-based line relative to the caller's starting line. */
  readonly line: number
  /** Short normalized text around the match. */
  readonly excerpt: string
  /** Stable matched-text fingerprint. */
  readonly fingerprint: string
}

interface TextSegment {
  readonly text: string
  readonly line: number
}

const TEXT_EXTENSIONS = new Set([
  '.cjs',
  '.css',
  '.html',
  '.htm',
  '.js',
  '.json',
  '.jsonc',
  '.jsx',
  '.md',
  '.mdx',
  '.mjs',
  '.svg',
  '.ts',
  '.tsx',
  '.txt',
  '.webmanifest',
  '.yaml',
  '.yml',
])

const SCRIPT_EXTENSIONS = new Set(['.cjs', '.js', '.jsx', '.mjs', '.ts', '.tsx'])
const JSON_EXTENSIONS = new Set(['.json', '.jsonc', '.webmanifest'])
const PACKAGE_METADATA_FIELDS = ['description', 'displayName', 'productName', 'title'] as const

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/gu, '\\$&')
}

function globToRegExp(pattern: string): RegExp {
  let source = '^'
  let index = 0
  while (index < pattern.length) {
    if (pattern.startsWith('**/', index)) {
      source += '(?:.*/)?'
      index += 3
      continue
    }
    if (pattern.startsWith('**', index)) {
      source += '.*'
      index += 2
      continue
    }
    const char = pattern[index]
    if (char === undefined) break
    if (char === '*') {
      source += '[^/]*'
    } else if (char === '?') {
      source += '[^/]'
    } else {
      source += escapeRegExp(char)
    }
    index += 1
  }
  return new RegExp(`${source}$`, 'u')
}

const ALLOWLIST_MATCHERS = BRAND_SURFACE_ALLOWLIST.map(entry => ({
  ...entry,
  pattern: globToRegExp(entry.path),
}))

/**
 * Return the explicit path allowance for a repository file.
 * @param file - repository-relative path with forward slashes.
 * @returns the matching allowance, or undefined when the file is scanned.
 */
export function allowlistForBrandPath(file: string): BrandAllowlistEntry | undefined {
  const normalized = file.replaceAll('\\', '/')
  const match = ALLOWLIST_MATCHERS.find(entry => entry.pattern.test(normalized))
  if (match === undefined) return undefined
  return { path: match.path, reason: match.reason }
}

function extensionOf(file: string): string {
  const slash = file.lastIndexOf('/')
  const dot = file.lastIndexOf('.')
  if (dot <= slash) return ''
  return file.slice(dot).toLowerCase()
}

function isTextFile(file: string): boolean {
  return TEXT_EXTENSIONS.has(extensionOf(file))
}

function isPackageMetadataFile(file: string): boolean {
  return /^(?:apps\/[^/]+|packages\/[^/]+\/[^/]+)\/package\.json$/u.test(file)
}

function isPackageReadme(file: string): boolean {
  return /^packages\/[^/]+\/[^/]+\/README(?:\.zh)?\.md$/u.test(file)
}

function isWebsiteSource(file: string): boolean {
  return file.startsWith('website/') && isTextFile(file)
}

/**
 * Classify a repository path into its closest user-visible brand category.
 * @param file - repository-relative path with forward slashes.
 * @returns the owning category, or undefined when the path is outside the audit.
 */
export function classifyBrandSurface(file: string): BrandSurfaceCategory | undefined {
  if (isPackageMetadataFile(file)) return 'package-metadata'
  if (file.startsWith('apps/cli/src/') && isTextFile(file)) return 'cli-source'
  if ((file === 'apps/web/index.html' || file.startsWith('apps/web/public/') || file.startsWith('apps/web/src/'))
    && isTextFile(file)) {
    return 'web-app'
  }
  if (/^packages\/client\/[^/]+\/(?:src|locale|locales)\//u.test(file) && isTextFile(file)) return 'client-ui'
  if (file === 'packages/boot/plugin-manager/src/tools.ts') return 'model-tool-descriptions'
  if (file === 'README.md' || file === 'README.zh.md' || isPackageReadme(file)) return 'user-docs'
  if (/^docs\/user\/.+\.mdx?$/u.test(file)
    || file === 'docs/cli-help.md'
    || file === 'docs/cli-help.zh.md'
    || file === 'docs/tool-catalog.md'
    || file === 'docs/tool-catalog.zh.md') {
    return 'user-docs'
  }
  if (isWebsiteSource(file) && !file.startsWith('website/tests/')) return 'user-docs'
  return undefined
}

function maskMatches(text: string, pattern: RegExp, keep?: (match: string) => boolean): string {
  const matcher = new RegExp(pattern.source, pattern.flags)
  return text.replace(matcher, (match) => {
    if (keep?.(match) === true) return match
    return match.replace(/[^\n]/gu, ' ')
  })
}

function maskTechnicalDshIdentifiers(text: string): string {
  let masked = text
  const dottedIdentifiers = /\b[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)+\b/gu
  masked = masked.replace(dottedIdentifiers, match =>
    /(?:^|\.)dsh(?:\.|$)/u.test(match) ? match.replace(/[^\n]/gu, ' ') : match)
  const hyphenatedIdentifiers = /\b(?:[A-Za-z0-9_-]+-)*dsh(?:-[A-Za-z0-9_-]+)*\b/gu
  masked = masked.replace(hyphenatedIdentifiers, match =>
    match === 'dsh' ? match : match.replace(/[^\n]/gu, ' '))
  return maskMatches(masked, /\bdsh:\/\/[^\s`"'<>]+/gu)
}

function maskContentAllowances(text: string): string {
  let masked = text
  for (const allowance of BRAND_CONTENT_ALLOWANCES) {
    masked = maskMatches(masked, allowance.pattern)
  }
  return masked
}

function lineAt(text: string, index: number, startLine: number): number {
  let line = startLine
  for (let cursor = 0; cursor < index; cursor += 1) {
    if (text.charCodeAt(cursor) === 10) line += 1
  }
  return line
}

function normalizeExcerpt(text: string, index: number, length: number): string {
  const start = Math.max(0, index - 56)
  const end = Math.min(text.length, index + length + 56)
  const excerpt = text.slice(start, end).replace(/\s+/gu, ' ').trim()
  const prefix = start > 0 ? '…' : ''
  const suffix = end < text.length ? '…' : ''
  return `${prefix}${excerpt}${suffix}`
}

function fingerprintFor(rule: BrandAuditRule, text: string, index: number, length: number): string {
  const matched = text.slice(index, index + length).replace(/\s+/gu, ' ').trim().toLowerCase()
  return createHash('sha256').update(JSON.stringify([rule, matched])).digest('hex')
}

interface RawMention {
  readonly rule: BrandAuditRule
  readonly index: number
  readonly length: number
}

function collect(text: string, rule: BrandAuditRule, pattern: RegExp): RawMention[] {
  const found: RawMention[] = []
  for (const match of text.matchAll(new RegExp(pattern.source, pattern.flags))) {
    found.push({ rule, index: match.index, length: match[0].length })
  }
  return found
}

/**
 * Find legacy brand mentions in a text fragment after technical exemptions.
 * @param text - decoded source text, document prose, or extracted string content.
 * @param startLine - one-based line of the first character in `text`.
 * @returns mentions ordered by source position, with stable matched-text fingerprints.
 */
export function findBrandMentions(text: string, startLine = 1): BrandMention[] {
  const allowed = maskContentAllowances(text)
  const pathMentions = collect(allowed, 'legacy-cli-path', /(?<![A-Za-z0-9_-])(?:(?:~|\$HOME)\/\.dsh|\.dsh-created-plugins)(?![A-Za-z0-9_-])/gu)
  const envMentions = collect(allowed, 'legacy-env-display', /\$DSH_[A-Z0-9_]+\b|%DSH_[A-Z0-9_]+%/gu)
  const technicalMasked = maskTechnicalDshIdentifiers(allowed)

  const harnessMentions = collect(technicalMasked, 'deepseek-harness', /\bDeepSeek[ \t]+Harness\b/giu)
  const withoutHarness = maskMatches(technicalMasked, /\bDeepSeek[ \t]+Harness\b/giu)
  const mentions = [
    ...pathMentions,
    ...envMentions,
    ...harnessMentions,
    ...collect(withoutHarness, 'deepseek', /\bDeepSeek\b/gu),
    ...collect(withoutHarness, 'legacy-dsh-label', /(?<![A-Za-z0-9_])DSH(?![A-Za-z0-9_])/gu),
    ...collect(withoutHarness, 'legacy-cli-command', /(?<![A-Za-z0-9_./-])dsh(?![A-Za-z0-9_/-])/gu),
  ].sort((left, right) => left.index - right.index || left.rule.localeCompare(right.rule))

  return mentions.map(mention => ({
    rule: mention.rule,
    line: lineAt(text, mention.index, startLine),
    excerpt: normalizeExcerpt(text, mention.index, mention.length),
    fingerprint: fingerprintFor(mention.rule, text, mention.index, mention.length),
  }))
}

function isModuleSpecifier(node: ts.StringLiteralLike): boolean {
  const parent = node.parent
  if (ts.isImportDeclaration(parent) || ts.isExportDeclaration(parent)) return parent.moduleSpecifier === node
  if (ts.isExternalModuleReference(parent)) return parent.expression === node
  if (ts.isCallExpression(parent) && parent.arguments[0] === node && ts.isIdentifier(parent.expression)) {
    return parent.expression.text === 'require' || parent.expression.text === 'import'
  }
  return false
}

function isDeclarationName(node: ts.StringLiteralLike): boolean {
  const parent = node.parent
  if (ts.isPropertyAssignment(parent)
    || ts.isPropertyDeclaration(parent)
    || ts.isPropertySignature(parent)
    || ts.isMethodDeclaration(parent)
    || ts.isMethodSignature(parent)
    || ts.isEnumMember(parent)
    || ts.isBindingElement(parent)) {
    return parent.name === node
  }
  return false
}

function shouldScanString(node: ts.StringLiteralLike): boolean {
  if (ts.isLiteralTypeNode(node.parent)) return false
  if (isModuleSpecifier(node) || isDeclarationName(node)) return false
  return true
}

function extractScriptSegments(file: string, sourceText: string): TextSegment[] {
  const sourceFile = ts.createSourceFile(file, sourceText, ts.ScriptTarget.Latest, true)
  const segments: TextSegment[] = []
  const add = (text: string, position: number): void => {
    if (text.trim().length === 0) return
    segments.push({ text, line: sourceFile.getLineAndCharacterOfPosition(position).line + 1 })
  }
  const visit = (node: ts.Node): void => {
    if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
      if (shouldScanString(node)) add(node.text, node.getStart(sourceFile))
      return
    }
    if (ts.isTemplateHead(node) || ts.isTemplateMiddle(node) || ts.isTemplateTail(node)) {
      add(node.text, node.getStart(sourceFile))
      return
    }
    if (ts.isJsxText(node)) {
      add(node.text, node.getStart(sourceFile))
      return
    }
    ts.forEachChild(node, visit)
  }
  visit(sourceFile)
  return segments
}

function collectJsonStrings(value: unknown, output: string[]): void {
  if (typeof value === 'string') {
    output.push(value)
    return
  }
  if (Array.isArray(value)) {
    for (const item of value) collectJsonStrings(item, output)
    return
  }
  if (isRecord(value)) {
    for (const item of Object.values(value)) collectJsonStrings(item, output)
  }
}

function lineForJsonText(sourceText: string, value: string): number {
  const needle = JSON.stringify(value)
  const index = sourceText.indexOf(needle)
  if (index < 0) return 1
  return lineAt(sourceText, index, 1)
}

function extractPackageMetadataSegments(sourceText: string): TextSegment[] {
  const parsed: unknown = JSON.parse(sourceText)
  if (!isRecord(parsed)) throw new Error('package metadata must be a JSON object')
  const values: string[] = []
  for (const field of PACKAGE_METADATA_FIELDS) {
    const value = parsed[field]
    if (typeof value === 'string') values.push(value)
  }
  const keywords = parsed.keywords
  if (Array.isArray(keywords)) {
    for (const keyword of keywords) {
      if (typeof keyword === 'string') values.push(keyword)
    }
  }
  const bin = parsed.bin
  if (typeof bin === 'string') {
    values.push(bin)
  } else if (isRecord(bin)) {
    for (const key of Object.keys(bin)) values.push(key)
  }
  return values.map(value => ({ text: value, line: lineForJsonText(sourceText, value) }))
}

function extractJsonSegments(sourceText: string): TextSegment[] {
  const parsed: unknown = JSON.parse(sourceText)
  const values: string[] = []
  collectJsonStrings(parsed, values)
  return values.map(value => ({ text: value, line: lineForJsonText(sourceText, value) }))
}

/**
 * Scan one in-memory surface file using the same format rules as repository discovery.
 * @param sourceText - complete file contents.
 * @param file - repository-relative path used to choose script syntax.
 * @param category - surface category to attach to findings.
 * @returns non-allowlisted legacy mentions in source order.
 */
export function scanBrandSource(
  sourceText: string,
  file: string,
  category: BrandSurfaceCategory,
): BrandFinding[] {
  let segments: TextSegment[]
  if (category === 'package-metadata') {
    segments = extractPackageMetadataSegments(sourceText)
  } else {
    const extension = extensionOf(file)
    if (SCRIPT_EXTENSIONS.has(extension)) segments = extractScriptSegments(file, sourceText)
    else if (JSON_EXTENSIONS.has(extension)) segments = extractJsonSegments(sourceText)
    else {
      let visibleText = sourceText
      if (extension === '.css') visibleText = maskMatches(visibleText, /\/\*[\s\S]*?\*\//gu)
      else if (extension === '.html' || extension === '.htm' || extension === '.svg') {
        visibleText = maskMatches(visibleText, /<!--[\s\S]*?-->/gu)
      }
      segments = [{ text: visibleText, line: 1 }]
    }
  }
  return segments.flatMap(segment =>
    findBrandMentions(segment.text, segment.line).map(mention => ({
      file,
      category,
      ...mention,
    })))
}

function listRepositoryFiles(repoRoot: string): string[] {
  const output = execFileSync('git', ['ls-files', '--cached', '--others', '--exclude-standard', '-z'], {
    cwd: repoRoot,
    encoding: 'utf8',
    maxBuffer: 64 * 1024 * 1024,
  })
  return [...new Set(output.split('\0').filter(file => file.length > 0))]
    .map(file => file.replaceAll('\\', '/'))
    .sort()
}

/**
 * Scan all user-visible brand surfaces in a repository.
 * @param repoRoot - repository root containing the working tree.
 * @returns scanned files, skipped allowlist count, and all legacy mentions.
 * @throws when a required category is empty or an eligible path is a symlink.
 */
export function scanBrandSurfaces(repoRoot: string): BrandSurfaceScan {
  const scannedFiles: BrandScannedFile[] = []
  const findings: BrandFinding[] = []
  let allowlistedFiles = 0
  for (const file of listRepositoryFiles(repoRoot)) {
    const category = classifyBrandSurface(file)
    if (category === undefined) continue
    if (allowlistForBrandPath(file) !== undefined) {
      allowlistedFiles += 1
      continue
    }
    const absolute = resolve(repoRoot, file)
    const stat = lstatSync(absolute, { throwIfNoEntry: false })
    if (stat === undefined) continue
    if (stat.isSymbolicLink()) throw new Error(`verify-brand-surfaces: surface symlink is unsupported: ${file}`)
    if (!stat.isFile()) continue
    const sourceText = readFileSync(absolute, 'utf8')
    scannedFiles.push({ file, category })
    findings.push(...scanBrandSource(sourceText, file, category))
  }
  for (const category of CATEGORY_ORDER) {
    if (!scannedFiles.some(file => file.category === category)) {
      throw new Error(`verify-brand-surfaces: scan omitted required category ${category}`)
    }
  }
  return { scannedFiles, allowlistedFiles, findings }
}

function baselineKey(file: string, rule: BrandAuditRule, fingerprint: string): string {
  return `${file}\0${rule}\0${fingerprint}`
}

function compareEntries(left: BrandBaselineEntry, right: BrandBaselineEntry): number {
  return RULE_ORDER.indexOf(left.rule) - RULE_ORDER.indexOf(right.rule)
    || left.fingerprint.localeCompare(right.fingerprint)
}

/**
 * Count current findings in the reviewed baseline format.
 * @param findings - findings to aggregate.
 * @returns sorted baseline entries with exact occurrence counts.
 */
export function countBrandFindings(findings: readonly BrandFinding[]): BrandSurfaceBaseline {
  const counts = new Map<string, BrandBaselineEntry>()
  for (const finding of findings) {
    const key = baselineKey(finding.file, finding.rule, finding.fingerprint)
    const previous = counts.get(key)
    if (previous === undefined) {
      counts.set(key, { rule: finding.rule, fingerprint: finding.fingerprint, count: 1 })
    } else {
      counts.set(key, { ...previous, count: previous.count + 1 })
    }
  }
  const files: Record<string, BrandBaselineEntry[]> = {}
  for (const finding of findings) {
    files[finding.file] ??= []
  }
  for (const [key, entry] of counts) {
    const [file] = key.split('\0')
    if (file !== undefined) files[file]?.push(entry)
  }
  for (const entries of Object.values(files)) entries.sort(compareEntries)
  const sortedFiles = Object.fromEntries(
    Object.entries(files).sort(([left], [right]) => left.localeCompare(right)),
  )
  return { version: 1, files: sortedFiles }
}

/**
 * Validate and narrow a parsed baseline document.
 * @param source - JSON text of the baseline file.
 * @returns validated baseline entries.
 * @throws when the baseline is malformed, names an allowlisted path, or grants an invalid entry.
 */
export function parseBrandBaseline(source: string): BrandSurfaceBaseline {
  const value: unknown = JSON.parse(source)
  if (!isRecord(value) || value.version !== 1 || !isRecord(value.files)) {
    throw new Error('verify-brand-surfaces: baseline must have version 1 and a files object')
  }
  const files: Record<string, readonly BrandBaselineEntry[]> = {}
  for (const [file, rawEntries] of Object.entries(value.files)) {
    if (file.startsWith('/') || file.includes('\\') || file.split('/').includes('..')) {
      throw new Error(`verify-brand-surfaces: invalid baseline path: ${file}`)
    }
    const allowlist = allowlistForBrandPath(file)
    if (allowlist !== undefined) {
      throw new Error(`verify-brand-surfaces: allowlisted path cannot be baselined: ${file} (${allowlist.reason})`)
    }
    if (classifyBrandSurface(file) === undefined) {
      throw new Error(`verify-brand-surfaces: invalid baseline path: ${file}`)
    }
    if (!Array.isArray(rawEntries) || rawEntries.length === 0) {
      throw new Error(`verify-brand-surfaces: baseline file has no entries: ${file}`)
    }
    const seen = new Set<string>()
    const entries: BrandBaselineEntry[] = []
    for (const rawEntry of rawEntries) {
      if (!isRecord(rawEntry)
        || typeof rawEntry.rule !== 'string'
        || !RULE_ORDER.includes(rawEntry.rule as BrandAuditRule)
        || typeof rawEntry.fingerprint !== 'string'
        || !/^[a-f0-9]{64}$/u.test(rawEntry.fingerprint)
        || typeof rawEntry.count !== 'number'
        || !Number.isSafeInteger(rawEntry.count)
        || rawEntry.count <= 0) {
        throw new Error(`verify-brand-surfaces: invalid baseline entry in ${file}`)
      }
      const rule = rawEntry.rule as BrandAuditRule
      const key = `${rule}\0${rawEntry.fingerprint}`
      if (seen.has(key)) {
        throw new Error(`verify-brand-surfaces: duplicate baseline entry in ${file}: ${rule}`)
      }
      seen.add(key)
      entries.push({ rule, fingerprint: rawEntry.fingerprint, count: rawEntry.count })
    }
    files[file] = entries.sort(compareEntries)
  }
  const sortedFiles = Object.fromEntries(
    Object.entries(files).sort(([left], [right]) => left.localeCompare(right)),
  )
  return { version: 1, files: sortedFiles }
}

/**
 * Compare current findings with a reviewed baseline.
 * @param findings - current non-allowlisted findings.
 * @param baseline - reviewed baseline entries.
 * @returns recorded, new, and stale occurrences.
 */
export function compareBrandFindings(
  findings: readonly BrandFinding[],
  baseline: BrandSurfaceBaseline,
): BrandBaselineComparison {
  const remaining = new Map<string, number>()
  for (const [file, entries] of Object.entries(baseline.files)) {
    for (const entry of entries) {
      remaining.set(baselineKey(file, entry.rule, entry.fingerprint), entry.count)
    }
  }
  const recorded: BrandFinding[] = []
  const added: BrandFinding[] = []
  for (const finding of findings) {
    const key = baselineKey(finding.file, finding.rule, finding.fingerprint)
    const allowance = remaining.get(key) ?? 0
    if (allowance > 0) {
      remaining.set(key, allowance - 1)
      recorded.push(finding)
    } else {
      added.push(finding)
    }
  }
  const stale: BrandStaleBaselineEntry[] = []
  for (const [file, entries] of Object.entries(baseline.files)) {
    for (const entry of entries) {
      const allowance = remaining.get(baselineKey(file, entry.rule, entry.fingerprint)) ?? 0
      if (allowance > 0) stale.push({ ...entry, file, count: allowance })
    }
  }
  return { recorded, added, stale }
}

/**
 * Parse audit command-line arguments.
 * @param args - arguments after the script name.
 * @returns selected mode and prune flag.
 * @throws for conflicting or unknown options.
 */
export function parseBrandAuditOptions(args: readonly string[]): BrandAuditOptions {
  let mode: BrandAuditMode | undefined
  let prune = false
  for (const arg of args) {
    if (arg === '--prune') {
      prune = true
      continue
    }
    let selected: BrandAuditMode | undefined
    if (arg === '--check') selected = 'check'
    else if (arg === '--report') selected = 'report'
    else if (arg === '--strict') selected = 'strict'
    else if (arg === '--help') throw new Error('Usage: verify-brand-surfaces [--check | --report | --strict] [--prune]')
    if (selected === undefined) throw new Error(`verify-brand-surfaces: unknown option ${arg}`)
    if (mode !== undefined && mode !== selected) {
      throw new Error('verify-brand-surfaces: choose only one of --check, --report, or --strict')
    }
    mode = selected
  }
  if (prune && mode !== undefined && mode !== 'check') {
    throw new Error('verify-brand-surfaces: --prune is available only in check mode')
  }
  return { mode: mode ?? 'check', prune }
}

function topFiles(findings: readonly BrandFinding[], limit: number): string[] {
  const counts = new Map<string, number>()
  for (const finding of findings) counts.set(finding.file, (counts.get(finding.file) ?? 0) + 1)
  return [...counts]
    .sort((left, right) => right[1] - left[1] || left[0].localeCompare(right[0]))
    .slice(0, limit)
    .map(([file, count]) => `${file} (${count})`)
}

function printSummary(
  scan: BrandSurfaceScan,
  comparison: BrandBaselineComparison,
  status: string,
): void {
  console.log(`verify-brand-surfaces: ${status}`)
  console.log(`  Scanned ${scan.scannedFiles.length} surface files; ${scan.allowlistedFiles} allowlisted candidates skipped.`)
  console.log(`  Found ${scan.findings.length} non-allowlisted legacy mentions: ${comparison.recorded.length} recorded, ${comparison.added.length} new, ${comparison.stale.length} stale baseline entries.`)
  for (const category of CATEGORY_ORDER) {
    const scanned = scan.scannedFiles.filter(file => file.category === category)
    const findings = scan.findings.filter(finding => finding.category === category)
    const recorded = comparison.recorded.filter(finding => finding.category === category).length
    const added = comparison.added.filter(finding => finding.category === category).length
    console.log(`  ${category}: ${findings.length} hits in ${new Set(findings.map(finding => finding.file)).size} of ${scanned.length} files (${recorded} recorded, ${added} new)`)
  }
  for (const rule of RULE_ORDER) {
    const count = scan.findings.filter(finding => finding.rule === rule).length
    console.log(`  ${rule}: ${count}`)
  }
  const concentrated = topFiles(scan.findings, 10)
  if (concentrated.length > 0) console.log(`  Largest files: ${concentrated.join(', ')}`)
}

function printFindings(findings: readonly BrandFinding[]): void {
  for (const finding of findings) {
    console.log(`  ${finding.file}:${finding.line} [${finding.rule}] ${finding.excerpt}`)
  }
}

function readBaseline(repoRoot: string): BrandSurfaceBaseline | undefined {
  const path = resolve(repoRoot, BRAND_BASELINE_PATH)
  if (!existsSync(path)) return undefined
  return parseBrandBaseline(readFileSync(path, 'utf8'))
}

/**
 * Execute one audit run and print its baseline summary.
 * @param repoRoot - repository root to scan.
 * @param options - selected audit mode and prune flag.
 * @returns process exit code: zero for a passing check or report, one for violations.
 */
export function verifyBrandSurfaces(repoRoot: string, options: BrandAuditOptions): number {
  const scan = scanBrandSurfaces(repoRoot)
  const baseline = readBaseline(repoRoot)
  const emptyBaseline: BrandSurfaceBaseline = { version: 1, files: {} }
  const comparison = compareBrandFindings(scan.findings, baseline ?? emptyBaseline)

  if (options.mode === 'strict') {
    const status = scan.findings.length === 0 ? 'OK — no non-allowlisted legacy mentions remain.' : 'FAIL — non-allowlisted legacy mentions remain.'
    printSummary(scan, comparison, status)
    return scan.findings.length === 0 ? 0 : 1
  }

  if (options.mode === 'report') {
    printSummary(scan, comparison, 'baseline report')
    printFindings(scan.findings)
    return 0
  }

  if (comparison.added.length > 0) {
    printSummary(scan, comparison, 'FAIL — new non-allowlisted legacy mentions were found.')
    console.error('New legacy brand mentions not recorded in the baseline:')
    printFindings(comparison.added.slice(0, 100))
    if (comparison.added.length > 100) {
      console.error(`  … ${comparison.added.length - 100} more new findings`)
    }
    return 1
  }

  if (baseline === undefined && scan.findings.length > 0) {
    printSummary(scan, comparison, `FAIL — missing ${BRAND_BASELINE_PATH}.`)
    return 1
  }

  if (options.prune && comparison.stale.length > 0) {
    writeFileSync(
      resolve(repoRoot, BRAND_BASELINE_PATH),
      `${JSON.stringify(countBrandFindings(scan.findings), null, 2)}\n`,
    )
  }

  const pruned = options.prune && comparison.stale.length > 0
    ? ` Pruned ${comparison.stale.length} stale baseline entries.`
    : ''
  printSummary(scan, comparison, `OK — no new legacy brand mentions.${pruned}`)
  if (!pruned && comparison.stale.length > 0) {
    console.log(`  ${comparison.stale.length} stale baseline entries can be removed with \`pnpm run verify-brand-surfaces --prune\`.`)
  }
  return 0
}

if (import.meta.filename === resolve(process.argv[1] ?? '')) {
  try {
    process.exitCode = verifyBrandSurfaces(REPO_ROOT, parseBrandAuditOptions(process.argv.slice(2)))
  } catch (error) {
    console.error(error instanceof Error ? error.message : String(error))
    process.exitCode = 1
  }
}
