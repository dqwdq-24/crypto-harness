import { describe, expect, it } from 'vitest'
import {
  allowlistForBrandPath,
  classifyBrandSurface,
  compareBrandFindings,
  countBrandFindings,
  findBrandMentions,
  parseBrandAuditOptions,
  parseBrandBaseline,
  scanBrandSource,
} from './verify-brand-surfaces.ts'

describe('brand surface classification', () => {
  it('covers every required surface category', () => {
    expect(classifyBrandSurface('apps/cli/src/args.ts')).toBe('cli-source')
    expect(classifyBrandSurface('apps/web/index.html')).toBe('web-app')
    expect(classifyBrandSurface('packages/client/ui-chat/src/client/view.tsx')).toBe('client-ui')
    expect(classifyBrandSurface('packages/boot/plugin-manager/src/tools.ts')).toBe('model-tool-descriptions')
    expect(classifyBrandSurface('packages/util/values/README.md')).toBe('user-docs')
    expect(classifyBrandSurface('apps/cli/package.json')).toBe('package-metadata')
  })

  it('applies only explicit narrow path exemptions', () => {
    expect(allowlistForBrandPath('LICENSE')?.reason).toMatch(/license/u)
    expect(allowlistForBrandPath('packages/client/ui-chat/tests/view.spec.ts')?.reason).toMatch(/Test code/u)
    expect(allowlistForBrandPath('docs/brand-surface-inventory.md')?.reason).toMatch(/audit data/u)
    expect(allowlistForBrandPath('packages/client/ui-settings-web-search/src/client/locales.ts')?.reason).toMatch(/provider labels/u)
    expect(allowlistForBrandPath('packages/client/ui-settings-web-search/src/client/WebSearchCard.tsx')).toBeUndefined()
    expect(allowlistForBrandPath('packages/client/ui-primitives/src/client/code-file-icon-artwork.manifest.json')?.reason).toMatch(/provenance/u)
    expect(allowlistForBrandPath('packages/client/ui-primitives/src/client/icons.tsx')).toBeUndefined()
    expect(allowlistForBrandPath('packages/client/ui-chat/src/client/view.tsx')).toBeUndefined()
  })
})

describe('legacy mention detection', () => {
  it('reports each rule without double-counting a longer product name', () => {
    const mentions = findBrandMentions('Run dsh web, then DSH. DeepSeek Harness uses DeepSeek.', 10)
    expect(mentions.map(mention => mention.rule)).toEqual([
      'legacy-cli-command',
      'legacy-dsh-label',
      'deepseek-harness',
      'deepseek',
    ])
    expect(mentions[0]?.line).toBe(10)
  })

  it('keeps technical provider names, attribution, and internal identifiers', () => {
    const allowed = [
      'Built on DeepSeek Harness.',
      'Use DEEPSEEK_API_KEY with https://api.deepseek.com/v1.',
      'Import @deepseek-ai/dsh-llm-deepseek and packages/llm/llm-deepseek.',
      'Keep engines.dsh, dsh.bundle, and dsh-resource://file/example.',
    ].join('\n')
    expect(findBrandMentions(allowed)).toEqual([])
    expect(findBrandMentions('DeepSeek powers this provider.').map(mention => mention.rule)).toEqual(['deepseek'])
  })

  it('flags legacy paths and displayed environment variables', () => {
    const mentions = findBrandMentions('Read ~/.dsh, .dsh-created-plugins, and $DSH_HOME/.env.')
    expect(mentions.map(mention => mention.rule)).toEqual([
      'legacy-cli-path',
      'legacy-cli-path',
      'legacy-env-display',
    ])
  })

  it('extracts only runtime strings and JSX text from TypeScript', () => {
    const source = [
      "import { value } from '@deepseek-ai/dsh-brand'",
      '// DeepSeek Harness in a comment is not user-visible runtime text.',
      "const label = 'DSH'",
      'const view = <span>DeepSeek Harness</span>',
    ].join('\n')
    const findings = scanBrandSource(source, 'packages/client/ui-chat/src/client/view.tsx', 'client-ui')
    expect(findings.map(finding => finding.rule)).toEqual(['legacy-dsh-label', 'deepseek-harness'])
  })

  it('scans only visible package metadata fields', () => {
    const metadata = JSON.stringify({
      name: '@deepseek-ai/dsh-example',
      description: 'DeepSeek Harness CLI',
      bin: { dsh: 'lib/bin.js' },
    }, null, 2)
    const findings = scanBrandSource(metadata, 'apps/cli/package.json', 'package-metadata')
    expect(findings.map(finding => finding.rule)).toEqual(['deepseek-harness', 'legacy-cli-command'])
  })
})

describe('baseline comparison', () => {
  const file = 'apps/cli/src/example.ts'
  const original = scanBrandSource("export const label = 'DSH'", file, 'cli-source')

  it('accepts recorded findings and flags additions', () => {
    const baseline = countBrandFindings(original)
    expect(compareBrandFindings(original, baseline).added).toEqual([])
    const expanded = scanBrandSource("export const label = 'DSH dsh'", file, 'cli-source')
    const comparison = compareBrandFindings(expanded, baseline)
    expect(comparison.added.map(finding => finding.rule)).toEqual(['legacy-cli-command'])
  })

  it('reports retired occurrences as stale', () => {
    const baseline = countBrandFindings(scanBrandSource("export const label = 'DSH dsh'", file, 'cli-source'))
    const comparison = compareBrandFindings(original, baseline)
    expect(comparison.stale.map(entry => entry.rule)).toEqual(['legacy-cli-command'])
  })

  it('rejects invalid or allowlisted baseline paths', () => {
    expect(() => parseBrandBaseline(JSON.stringify({
      version: 1,
      files: {
        LICENSE: [{ rule: 'deepseek', fingerprint: 'a'.repeat(64), count: 1 }],
      },
    }))).toThrow(/allowlisted path/u)
    expect(() => parseBrandAuditOptions(['--report', '--prune'])).toThrow(/check mode/u)
  })
})
