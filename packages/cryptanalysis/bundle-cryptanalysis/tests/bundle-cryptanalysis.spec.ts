import { readFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { PROFILE_TEMPLATES } from '@deepseek-ai/dsh-official-bundles'
import { parse } from 'yaml'
import { describe, expect, it } from 'vitest'

const patchPath = fileURLToPath(new URL('../cordis.patch.yml', import.meta.url))
const overlayPath = fileURLToPath(new URL('../pqagent.patch.yml', import.meta.url))

describe('bundle-cryptanalysis', () => {
  it('is a default Web layer with discovery enabled and the unconfigured command adapter off', async () => {
    expect(PROFILE_TEMPLATES.web?.bundles).toContain('@deepseek-ai/dsh-bundle-cryptanalysis')
    const patch = parse(await readFile(patchPath, 'utf8')) as Array<{
      insert: Array<{ id: string; name: string; disabled?: boolean }>
    }>
    expect(patch).toHaveLength(1)
    expect(patch[0]?.insert).toEqual([
      { id: 'skill-cryptanalysis', name: '@deepseek-ai/dsh-skill-cryptanalysis' },
      { id: 'tool-cryptanalysis-local', name: '@deepseek-ai/dsh-tool-cryptanalysis-local', disabled: true },
    ])
  })

  it('ships the PQAgent overlay as an opt-in package export without changing the default bundle patch', async () => {
    const manifest = JSON.parse(await readFile(
      fileURLToPath(new URL('../package.json', import.meta.url)),
      'utf8',
    )) as {
      exports?: Record<string, string>
      files?: string[]
      dsh?: { bundle?: { patch?: string } }
    }
    expect(manifest.dsh?.bundle?.patch).toBe('./cordis.patch.yml')
    expect(manifest.exports?.['./pqagent.patch.yml']).toBe('./pqagent.patch.yml')
    expect(manifest.files).toContain('pqagent.patch.yml')
    expect(await readFile(overlayPath, 'utf8')).toContain('id: tool-cryptanalysis-local')
    expect(PROFILE_TEMPLATES.web?.bundles).toContain('@deepseek-ai/dsh-bundle-cryptanalysis')
  })

  it('provides a later-layer overlay that disables both inserted rows', async () => {
    const overlay = parse(await readFile(
      fileURLToPath(new URL('./fixtures/cryptanalysis-disabled.patch.yml', import.meta.url)),
      'utf8',
    )) as Array<{ id: string; disabled?: boolean }>
    expect(overlay).toEqual([
      { id: 'skill-cryptanalysis', disabled: true },
      { id: 'tool-cryptanalysis-local', disabled: true },
    ])
  })
})
