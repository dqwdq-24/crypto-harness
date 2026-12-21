import { mkdtemp, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { afterEach, describe, expect, it } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import Include from '@deepseek-ai/cordis-plugin-include'
import Loader from '@deepseek-ai/cordis-plugin-loader'
import RemoteAccessService from '@deepseek-ai/dsh-api-remote-access'
import type { SessionId } from '@deepseek-ai/dsh-session'
import Storage from '@deepseek-ai/dsh-storage'
import { DomainFacility } from '@deepseek-ai/dsh-storage-domain'
import CryptoTenants, { cryptoUserOf } from '../src/index.ts'
import {
  MemoryStorageBackend,
} from '../../../storage/storage-domain/tests/helpers/memory-backend.ts'

let root: string | undefined
let context: Context | undefined

afterEach(async () => {
  await context?.fiber.dispose()
  context = undefined
  if (root !== undefined) await rm(root, { recursive: true, force: true })
  root = undefined
})

describe('crypto-tenant real Loader composition', () => {
  it('loads the default service entry with validated config and publishes its policy', async () => {
    root = await mkdtemp(join(tmpdir(), 'dsh-crypto-tenant-loader-'))
    const tenantsRoot = join(root, 'tenants')
    const configPath = join(root, 'cordis.yml')
    await writeFile(configPath, [
      "- name: '@deepseek-ai/dsh-crypto-tenant'",
      '  config:',
      `    tenantsRoot: ${JSON.stringify(tenantsRoot)}`,
      '',
    ].join('\n'))
    context = new Context()
    context.baseUrl = pathToFileURL(root).href + '/'
    await context.plugin(Storage)
    context.storage.backend.register('memory', new MemoryStorageBackend())
    const facility = new DomainFacility(context, { backend: 'memory', routes: {} })
    context.storage.mount('domain', facility)
    context.provide('storageDomain', facility)
    new RemoteAccessService(context)
    await context.plugin(Loader)
    context.loader.builtins.include = Include
    context.loader.internal = {
      version: 'v2',
      async import(specifier: string) {
        if (specifier === '@deepseek-ai/dsh-crypto-tenant') return CryptoTenants
        throw new Error(`Unexpected Loader import: ${specifier}`)
      },
    } as never
    await context.loader.create({
      name: 'cordis:include',
      config: { path: pathToFileURL(configPath).href },
    })
    await context.loader.await()

    const tenants = context.get('cryptoTenants')
    expect(tenants).toBeInstanceOf(CryptoTenants)
    const principal = { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice' } as const
    expect(context.remoteAccess.decide({
      principal,
      action: 'session/prompt',
      resources: [{ kind: 'session', id: 'unowned' as SessionId }],
    })).toEqual({ kind: 'deny', reason: 'not-owned' })
    expect(cryptoUserOf(undefined)).toBeUndefined()
  })
})
