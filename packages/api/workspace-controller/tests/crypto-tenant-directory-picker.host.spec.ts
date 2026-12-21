import { mkdir, mkdtemp, realpath, rm, symlink } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import RemoteAccessService from '@deepseek-ai/dsh-api-remote-access'
import CryptoTenants from '@deepseek-ai/dsh-crypto-tenant'
import BrowseDirectoryPicker from '@deepseek-ai/dsh-host-directory-picker-browse'
import Storage from '@deepseek-ai/dsh-storage'
import { DomainFacility } from '@deepseek-ai/dsh-storage-domain'
import type { CryptoUserPrincipal, PeerId, PeerScope, RemoteInvocation } from '@deepseek-ai/dsh-typert-protocol'
import { DirectoryPickerController } from '../src/directory-picker.ts'
import {
  MemoryMediaPool,
  MemoryStorageBackend,
} from '../../../storage/storage-domain/tests/helpers/memory-backend.ts'

const contexts: Context[] = []
const roots: string[] = []
const ALICE: CryptoUserPrincipal = { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice', displayName: 'Alice' }
const BOB: CryptoUserPrincipal = { kind: 'crypto-user', userId: 'b'.repeat(64), subject: 'bob', displayName: 'Bob' }

afterEach(async () => {
  await Promise.all(contexts.splice(0).map(ctx => ctx.fiber.dispose()))
  await Promise.all(roots.splice(0).map(root => rm(root, { recursive: true, force: true })))
})

function asUser(ctx: Context, principal: PeerScope['principal']): Context {
  const invocation: RemoteInvocation = {
    request: { namespace: 'directoryPicker', method: 'list', args: {} },
    service: 'directoryPickerController',
    peer: {
      id: 'tenant-picker-peer' as PeerId,
      ctx,
      principal,
      interactions: 'answer',
      signal: new AbortController().signal,
      dispose: async () => {},
    },
    signal: new AbortController().signal,
    uplink: <In>(): AsyncIterable<In> => ({
      [Symbol.asyncIterator]: () => ({ next: async () => ({ done: true, value: undefined }) }),
    }),
  }
  return ctx.extend({ invocation })
}

async function harness() {
  const directory = await realpath(await mkdtemp(join(tmpdir(), 'dsh-crypto-directory-picker-')))
  roots.push(directory)
  const ctx = new Context()
  contexts.push(ctx)
  await ctx.plugin(Storage)
  ctx.storage.backend.register('memory', new MemoryStorageBackend(new MemoryMediaPool()))
  const domain = new DomainFacility(ctx, { backend: 'memory', routes: {} })
  ctx.storage.mount('domain', domain)
  ctx.provide('storageDomain', domain)
  new RemoteAccessService(ctx)
  await ctx.plugin(CryptoTenants, { tenantsRoot: join(directory, 'tenants') }).await()
  await ctx.plugin(BrowseDirectoryPicker, { maxEntries: 100 }).await()
  new DirectoryPickerController(ctx)
  const tenant = ctx.get('cryptoTenants')!
  const aliceRoot = await tenant.ensureWorkspaceRoot(ALICE.userId)
  await mkdir(join(aliceRoot, 'project'))
  return { ctx, directory, aliceRoot, tenant }
}

describe('Crypto user directory picker containment', () => {
  it.skipIf(process.platform === 'win32')('defaults to the tenant workspace, hides escaping symlinks, and never exposes host ancestors', async () => {
    const { ctx, directory, aliceRoot } = await harness()
    const outside = join(directory, 'outside')
    await mkdir(outside)
    await symlink(outside, join(aliceRoot, 'escape'), 'dir')
    const alice = asUser(ctx, ALICE)
    const signal = new AbortController().signal
    const listing = await alice.directoryPickerController.list(undefined, signal)
    expect(listing.path).toBe(aliceRoot)
    expect(listing.home).toBe(aliceRoot)
    expect(listing.crumbs).toEqual([{ name: 'workspace', path: aliceRoot, hidden: false }])
    expect(listing.entries.map(entry => entry.name)).toEqual(['project'])
    expect(listing.truncated).toBe(true)
    expect(listing.crumbs.some(crumb => crumb.path === '/')).toBe(false)
  })

  it.skipIf(process.platform === 'win32')('rejects foreign roots and escaping symlinks for both listing and creation', async () => {
    const { ctx, directory, aliceRoot } = await harness()
    const outside = join(directory, 'outside')
    await mkdir(outside)
    await symlink(outside, join(aliceRoot, 'escape'), 'dir')
    const signal = new AbortController().signal
    await expect(asUser(ctx, BOB).directoryPickerController.list(aliceRoot, signal))
      .rejects.toMatchObject({ code: 'directory-picker/outside-workspace' })
    await expect(asUser(ctx, ALICE).directoryPickerController.createDirectory(aliceRoot, 'inside'))
      .resolves.toBe(join(aliceRoot, 'inside'))
    await expect(asUser(ctx, ALICE).directoryPickerController.createDirectory(join(aliceRoot, 'escape'), 'outside'))
      .rejects.toMatchObject({ code: 'directory-picker/outside-workspace' })
    await expect(asUser(ctx, BOB).directoryPickerController.createDirectory(aliceRoot, 'foreign'))
      .rejects.toMatchObject({ code: 'directory-picker/outside-workspace' })
  })
})
