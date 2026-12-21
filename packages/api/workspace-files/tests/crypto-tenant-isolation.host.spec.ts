import { mkdir, mkdtemp, realpath, rm, symlink, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import { brandString } from '@deepseek-ai/dsh-brand'
import { createLiveSession, MemorySessionDataService } from '@deepseek-ai/dsh-agent-loop-testkit'
import TypertGatewayService from '@deepseek-ai/dsh-api-gateway'
import RemoteAccessService from '@deepseek-ai/dsh-api-remote-access'
import CryptoTenants from '@deepseek-ai/dsh-crypto-tenant'
import { LocalFileSystem } from '@deepseek-ai/dsh-fs-local'
import type { SessionId } from '@deepseek-ai/dsh-session'
import SessionStore from '@deepseek-ai/dsh-session-store'
import Storage from '@deepseek-ai/dsh-storage'
import { DomainFacility } from '@deepseek-ai/dsh-storage-domain'
import type { CryptoUserPrincipal, PeerId, PeerScope } from '@deepseek-ai/dsh-typert-protocol'
import TypertRegistry from '@deepseek-ai/dsh-typert-registry'
import WorkspaceFiles from '../src/index.ts'
import {
  MemoryMediaPool,
  MemoryStorageBackend,
} from '../../../storage/storage-domain/tests/helpers/memory-backend.ts'

const contexts: Context[] = []
const roots: string[] = []
const ALICE: CryptoUserPrincipal = { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice', displayName: 'Alice' }
const BOB: CryptoUserPrincipal = { kind: 'crypto-user', userId: 'b'.repeat(64), subject: 'bob', displayName: 'Bob' }
const OWNER = { kind: 'owner' } as const

const CAPS = {
  maxBytes: 1024,
  maxFileBytes: 1024,
  maxLines: 100,
  maxEntries: 100,
  search: { maxResults: 100, maxEntries: 1000, graceMs: 3000, timeoutMs: 30_000, stderrMaxBytes: 65_536 },
}

afterEach(async () => {
  await Promise.all(contexts.splice(0).map(ctx => ctx.fiber.dispose()))
  await Promise.all(roots.splice(0).map(root => rm(root, { recursive: true, force: true })))
})

function peer(ctx: Context, principal: PeerScope['principal'], name: string): PeerScope {
  const controller = new AbortController()
  return {
    id: name as PeerId,
    ctx,
    principal,
    interactions: 'answer',
    signal: controller.signal,
    dispose: async () => { controller.abort() },
  }
}

async function harness() {
  const temp = await realpath(await mkdtemp(join(tmpdir(), 'dsh-crypto-workspace-files-')))
  roots.push(temp)
  const ctx = new Context()
  contexts.push(ctx)
  await ctx.plugin(Storage)
  ctx.storage.backend.register('memory', new MemoryStorageBackend(new MemoryMediaPool()))
  const domain = new DomainFacility(ctx, { backend: 'memory', routes: {} })
  ctx.storage.mount('domain', domain)
  ctx.provide('storageDomain', domain)
  new RemoteAccessService(ctx)
  await ctx.plugin(CryptoTenants, { tenantsRoot: join(temp, 'tenants') }).await()
  const tenant = ctx.get('cryptoTenants')!
  const aliceRoot = await tenant.ensureWorkspaceRoot(ALICE.userId)
  const bobRoot = await tenant.ensureWorkspaceRoot(BOB.userId)
  await mkdir(join(aliceRoot, 'dir'))
  const outside = join(temp, 'outside')
  await mkdir(outside)
  await writeFile(join(aliceRoot, 'inside.txt'), 'inside\n')
  await writeFile(join(aliceRoot, 'dir', 'file.txt'), 'nested\n')
  await writeFile(join(outside, 'secret.txt'), 'outside secret\n')
  if (process.platform !== 'win32') await symlink(outside, join(aliceRoot, 'escape'), 'dir')

  await ctx.plugin(SessionStore)
  await ctx.plugin(MemorySessionDataService)
  await ctx.plugin(LocalFileSystem, { cwd: aliceRoot })
  ctx.provide('sandboxPolicy', {
    workspaceRoot: aliceRoot,
    resolve: ({ session }: { readonly session: { readonly header: { readonly cwd?: string } } }) => ({
      mode: 'workspace-write',
      workspaceRoot: session.header.cwd ?? aliceRoot,
    }),
  } as never)
  await ctx.plugin(TypertRegistry)
  await ctx.plugin(WorkspaceFiles, CAPS).await()
  await ctx.plugin(TypertGatewayService).await()
  const aliceSession = brandString<SessionId>('alice-file-session')
  const bobSession = brandString<SessionId>('bob-file-session')
  const outsideSession = brandString<SessionId>('alice-outside-session')
  await createLiveSession(ctx, { id: aliceSession, meta: { cwd: aliceRoot } })
  await createLiveSession(ctx, { id: bobSession, meta: { cwd: bobRoot } })
  await createLiveSession(ctx, { id: outsideSession, meta: { cwd: outside } })
  await tenant.assignSessionOwner(aliceSession, ALICE.userId)
  await tenant.assignSessionOwner(bobSession, BOB.userId)
  await tenant.assignSessionOwner(outsideSession, ALICE.userId)

  const call = (
    principal: PeerScope['principal'],
    method: string,
    args: Readonly<Record<string, unknown>>,
  ): Promise<unknown> => ctx.typertGateway.invoke({
    peer: peer(ctx, principal, `peer-${method}-${principal.kind}`),
    namespace: 'workspaceFiles',
    method,
    args,
  })
  return { ctx, aliceRoot, bobRoot, outside, aliceSession, bobSession, outsideSession, call }
}

describe('Crypto user Workspace file containment', () => {
  it('reads, stats, and lists only inside the owned Session workspace', async () => {
    const h = await harness()
    const read = await h.call(ALICE, 'read', {
      workspaceFileScopeId: h.aliceSession, path: 'inside.txt', range: {},
    }) as { readonly text: string }
    expect(read.text).toBe('inside')
    await expect(h.call(ALICE, 'stat', {
      workspaceFileScopeId: h.aliceSession, path: 'dir/file.txt',
    })).resolves.toMatchObject({ bytes: 7 })
    const listing = await h.call(ALICE, 'list', {
      workspaceFileScopeId: h.aliceSession, path: 'dir',
    }) as { readonly entries: readonly { readonly name: string }[] }
    expect(listing.entries.map(entry => entry.name)).toEqual(['file.txt'])
  })

  it.skipIf(process.platform === 'win32')('rejects absolute paths, symlink escapes, search roots, and foreign Sessions', async () => {
    const h = await harness()
    const outside = join(h.outside, 'secret.txt')
    for (const [method, args] of [
      ['read', { workspaceFileScopeId: h.aliceSession, path: outside, range: {} }],
      ['stat', { workspaceFileScopeId: h.aliceSession, path: outside }],
      ['readBytes', { workspaceFileScopeId: h.aliceSession, path: outside, options: {} }],
      ['list', { workspaceFileScopeId: h.aliceSession, path: 'escape' }],
    ] as const) {
      await expect(h.call(ALICE, method, args)).rejects.toMatchObject({
        code: 'workspace-file/outside-workspace',
      })
    }
    await expect(h.call(ALICE, 'search', {
      workspaceFileScopeId: h.outsideSession,
      request: { query: 'secret', excludedPaths: [], includeHidden: false, respectGitignore: false },
    })).rejects.toMatchObject({ code: 'workspace-file/outside-workspace' })
    await expect(h.call(ALICE, 'read', {
      workspaceFileScopeId: h.bobSession, path: 'inside.txt', range: {},
    })).rejects.toMatchObject({ code: 'remote-access/denied' })

    const changes = await h.ctx.typertGateway.stream({
      peer: peer(h.ctx, ALICE, 'alice-changes'),
      namespace: 'workspaceFiles',
      method: 'changes',
      args: { workspaceFileScopeId: h.aliceSession, path: 'escape' },
    })
    await expect(changes[Symbol.asyncIterator]().next()).rejects.toMatchObject({
      code: 'workspace-file/outside-workspace',
    })
  })

  it('keeps owner absolute-path reads unchanged', async () => {
    const h = await harness()
    const read = await h.call(OWNER, 'read', {
      workspaceFileScopeId: h.aliceSession,
      path: join(h.outside, 'secret.txt'),
      range: {},
    }) as { readonly text: string }
    expect(read.text).toBe('outside secret')
  })
})
