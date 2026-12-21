/** Default Web composition and explicit mock overlay for Crypto authentication. */
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { Context } from '@deepseek-ai/cordis'
import Loader from '@deepseek-ai/cordis-plugin-loader'
import { parseEntryYaml } from '@deepseek-ai/cordis-plugin-include'
import CryptoAuth from '@deepseek-ai/dsh-crypto-auth'
import { expect, it, onTestFinished } from 'vitest'

interface PatchRow {
  readonly id?: string
  readonly name?: string
  readonly disabled?: boolean
  readonly config?: Record<string, unknown>
  readonly insert?: readonly PatchRow[]
}

function readPatches(url: URL): PatchRow[] {
  return parseEntryYaml(readFileSync(fileURLToPath(url), 'utf8')) as PatchRow[]
}

const base = readPatches(new URL('../../base/cordis.patch.yml', import.meta.url))
const web = readPatches(new URL('../cordis.patch.yml', import.meta.url))
const mock = readPatches(new URL('../crypto-mock.patch.yml', import.meta.url))

function apply(rows: PatchRow[], patches: readonly PatchRow[]): PatchRow[] {
  const result = rows.map(row => ({ ...row }))
  for (const patch of patches) {
    if (patch.insert !== undefined) {
      for (const row of patch.insert) {
        const index = result.findIndex(candidate => candidate.id === row.id)
        if (index === -1) result.push({ ...row })
        else result[index] = { ...row }
      }
      continue
    }
    if (patch.id === undefined) continue
    const index = result.findIndex(candidate => candidate.id === patch.id)
    if (index === -1) continue
    result[index] = { ...result[index], ...patch }
  }
  return result
}

function row(rows: readonly PatchRow[], id: string): PatchRow {
  const found = rows.find(candidate => candidate.id === id)
  if (found === undefined) throw new Error(`missing patch row ${id}`)
  return found
}

it('defaults the Web profile to launch-token local auth and hides DeepSeek account UI', () => {
  const rows = apply(apply([], base), web)
  expect(row(rows, 'authentication-token').disabled).not.toBe(true)
  expect(row(rows, 'crypto-auth')).toMatchObject({
    name: '@deepseek-ai/dsh-crypto-auth',
    config: { mode: 'local' },
  })
  expect(row(rows, 'crypto-tenant')).toMatchObject({
    name: '@deepseek-ai/dsh-crypto-tenant',
  })
  expect(row(rows, 'llm-crypto-platform').disabled).toBe(true)
  expect(row(rows, 'ui-crypto-auth').name).toBe('@deepseek-ai/dsh-client-ui-crypto-auth')
  expect(row(rows, 'deepseek-account').disabled).toBe(true)
  expect(row(rows, 'llm-deepseek-account').disabled).toBe(true)
  expect(row(rows, 'ui-settings-account').disabled).toBe(true)
  expect(row(rows, 'ui-account-notifications').disabled).toBe(true)
  expect(row(rows, 'deepseek-chat-import').disabled).toBe(true)
})

it('switches to the real mock cookie/peer flow and enables its explicit model route with the mock overlay', () => {
  const defaults = apply(apply([], base), web)
  const rows = apply(defaults, mock)
  expect(row(rows, 'authentication-token').disabled).toBe(true)
  expect(row(rows, 'crypto-auth')).toMatchObject({ config: { mode: 'mock' } })
  expect(row(rows, 'crypto-tenant')).toMatchObject({ name: '@deepseek-ai/dsh-crypto-tenant' })
  expect(row(rows, 'llm-crypto-platform')).toMatchObject({
    disabled: false,
    config: {
      provider: 'crypto-platform',
      displayName: 'Crypto Platform',
      models: [{ id: 'mock-crypto-model', name: 'Mock crypto model', inputModalities: ['text'] }],
    },
  })
  expect(row(rows, 'agent-default-model')).toMatchObject({
    config: { provider: 'crypto-platform', model: 'mock-crypto-model' },
  })
})

it('boots the configured local row through the real Loader without registering interactive routes', async () => {
  const rows = apply(apply([], base), web)
  const configured = row(rows, 'crypto-auth')
  const ctx = new Context()
  onTestFinished(() => ctx.fiber.dispose())
  ctx.provide('connection', {})
  ctx.provide('connection.authentication', { register: () => () => {} })
  ctx.provide('credentials', {})
  ctx.provide('webServer', { protocol: 'http:', register: () => () => {} })
  ctx.provide('webApp', { getAdvertisedUrl: () => 'http://localhost:3080' })
  await ctx.plugin(Loader).await()
  ctx.loader.builtins.cryptoAuth = CryptoAuth
  await ctx.loader.root.update([{ id: 'crypto-auth', name: 'cordis:cryptoAuth', config: configured.config }])
  await ctx.loader.await()
  expect(ctx.get('cryptoAuth')?.mode).toBe('local')
  expect(ctx.get('cryptoAuth')?.interactive).toBe(false)
})
