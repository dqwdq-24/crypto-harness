/** Deployment persona content and its intentional preset specializations. */
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { parseEntryYaml } from '@deepseek-ai/cordis-plugin-include'
import { describe, expect, it } from 'vitest'

interface PatchRow {
  readonly id?: string
  readonly config?: Record<string, unknown>
  readonly insert?: readonly PatchRow[]
}

interface PersonaConfig {
  readonly prefix?: unknown
  readonly suffix?: unknown
  readonly complete?: unknown
}

const IDENTITY_OPENING = 'You are crypto-harness, an AI coding assistant for cryptography development'
const ASSESSMENT_OPENING = '你是 crypto-harness 密码学研发与编程助手'
const ASSESSMENT_ENDING = '基础模型名称按实际配置回答。'

function readPatch(name: string): PatchRow[] {
  return parseEntryYaml(readFileSync(fileURLToPath(new URL(name, import.meta.url)), 'utf8')) as PatchRow[]
}

function personaConfig(name: string): PersonaConfig {
  const rows = readPatch(name)
  const preset = rows.flatMap(row => row.insert ?? []).find(candidate => candidate.id?.startsWith('preset-'))
  const plugins = preset?.config?.['plugins']
  if (!Array.isArray(plugins)) throw new Error(`missing preset plugins for ${name}`)
  const persona = plugins.find((plugin): plugin is PatchRow =>
    typeof plugin === 'object' && plugin !== null && (plugin as PatchRow).id === 'persona')
  const config = persona?.config
  if (config === undefined) throw new Error('missing persona config')
  return config
}

function expectCryptoHarnessAssessment(prefix: unknown): asserts prefix is string {
  expect(prefix).toContain(IDENTITY_OPENING)
  expect(prefix).toContain('Your underlying model is {{model}}.')
  expect(prefix).toContain(ASSESSMENT_OPENING)
  expect(prefix).toContain(ASSESSMENT_ENDING)
  expect(prefix).not.toContain('{{cwd}}')
}

describe('shipped Web personas', () => {
  const web = readPatch('../cordis.patch.yml')
  const systemPrompt = web.find(row => row.id === 'system-prompt')?.config
  const standard = personaConfig('../presets/standard.patch.yml')

  it('owns the complete default and standard prompt without the fixed Harness opener', () => {
    expect(systemPrompt).toMatchObject({ includeHarnessIdentity: false })
    expectCryptoHarnessAssessment(systemPrompt?.['personaPrefix'])
    expect(standard.prefix).toBe(systemPrompt?.['personaPrefix'])
    expect(standard).not.toHaveProperty('suffix')
    expect(personaConfig('../presets/ptc.patch.yml').prefix).toBe(standard.prefix)
  })

  it('keeps the Creator customization while chat and minimal remain intentionally specialized', () => {
    const creator = personaConfig('../presets/cordis.patch.yml')
    expect(creator.prefix).toBe(`${String(standard.prefix)}\n\nYou help the user customize Crypto Harness itself.`)
    expect(creator).not.toHaveProperty('suffix')

    const chat = personaConfig('../presets/chat.patch.yml')
    expect(chat.prefix).toContain(IDENTITY_OPENING)
    expect(chat.prefix).not.toContain(ASSESSMENT_OPENING)
    expect(chat).toMatchObject({ complete: true, includeRuntimeContext: false })

    const minimal = personaConfig('../presets/minimal.patch.yml')
    expect(minimal).toMatchObject({
      prefix: 'You are a helpful software engineer assistant.',
      complete: true,
      includeRuntimeContext: false,
    })
  })
})
