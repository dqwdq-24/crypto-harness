import { mkdir, mkdtemp, realpath, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import TypertGatewayService from '@deepseek-ai/dsh-api-gateway'
import RemoteAccessService from '@deepseek-ai/dsh-api-remote-access'
import CryptoTenants from '@deepseek-ai/dsh-crypto-tenant'
import SessionStore from '@deepseek-ai/dsh-session-store'
import Storage from '@deepseek-ai/dsh-storage'
import { DomainFacility } from '@deepseek-ai/dsh-storage-domain'
import type { CryptoUserPrincipal, PeerId, PeerScope } from '@deepseek-ai/dsh-typert-protocol'
import TypertRegistry from '@deepseek-ai/dsh-typert-registry'
import WorkspaceRegistry from '@deepseek-ai/dsh-workspace'
import type { WorkspaceId } from '@deepseek-ai/dsh-workspace/types'
import WorkspaceController from '../src/index.ts'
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
  const root = await realpath(await mkdtemp(join(tmpdir(), 'dsh-crypto-workspace-isolation-')))
  roots.push(root)
  const ctx = new Context()
  contexts.push(ctx)
  await ctx.plugin(TypertRegistry)
  await ctx.plugin(SessionStore)
  await ctx.plugin(Storage)
  ctx.storage.backend.register('memory', new MemoryStorageBackend(new MemoryMediaPool()))
  const domain = new DomainFacility(ctx, { backend: 'memory', routes: {} })
  ctx.storage.mount('domain', domain)
  ctx.provide('storageDomain', domain)
  ctx.provide('sessionPersistence', { list: () => Promise.resolve([]) } as never)
  new RemoteAccessService(ctx)
  const tenantsRoot = join(root, 'tenants')
  await ctx.plugin(CryptoTenants, { tenantsRoot }).await()
  ctx.typert.resources.register('session', { field: 'sessionId' })
  await ctx.plugin(WorkspaceRegistry).await()
  await ctx.plugin(WorkspaceController, { documentsDirectory: root }).await()
  await ctx.plugin(TypertGatewayService).await()
  const call = (
    principal: PeerScope['principal'],
    method: string,
    args: Readonly<Record<string, unknown>>,
  ): Promise<unknown> => ctx.typertGateway.invoke({
    peer: peer(ctx, principal, `peer-${method}-${principal.kind}`),
    namespace: 'workspace',
    method,
    args,
  })
  return { ctx, root, tenantsRoot, call }
}

describe('Crypto user Workspace isolation', () => {
  it('initializes and creates Workspaces only under the caller tenant root and records ownership', async () => {
    const { ctx, call } = await harness()
    const aliceDefault = await call(ALICE, 'initializeDefault', {}) as {
      readonly workspace: { readonly workspaceId: WorkspaceId; readonly path: string }
    }
    const bobDefault = await call(BOB, 'initializeDefault', {}) as {
      readonly workspace: { readonly workspaceId: WorkspaceId; readonly path: string }
    }
    const tenants = ctx.get('cryptoTenants')!
    expect(aliceDefault.workspace.path).toBe(join(await realpath(join(ctx.get('cryptoTenants')!.root)), ALICE.userId, 'workspace'))
    expect(bobDefault.workspace.path).not.toBe(aliceDefault.workspace.path)
    expect(tenants.workspaceOwner(aliceDefault.workspace.workspaceId)).toBe(ALICE.userId)
    expect(tenants.workspaceOwner(bobDefault.workspace.workspaceId)).toBe(BOB.userId)

    const project = join(aliceDefault.workspace.path, 'project')
    await mkdir(project)
    const created = await call(ALICE, 'create', { request: { path: project } }) as {
      readonly workspace: { readonly workspaceId: WorkspaceId }
    }
    expect(tenants.workspaceOwner(created.workspace.workspaceId)).toBe(ALICE.userId)
    await expect(call(BOB, 'create', { request: { path: project } })).rejects.toMatchObject({
      code: 'crypto-tenant/outside-root',
    })
    const outside = join(await realpath(ctx.get('cryptoTenants')!.root), 'outside')
    await mkdir(outside)
    await expect(call(ALICE, 'create', { request: { path: outside } })).rejects.toMatchObject({
      code: 'crypto-tenant/outside-root',
    })
  })

  it('denies foreign Workspace mutation and reordering anchors reachable only through the request', async () => {
    const { ctx, call } = await harness()
    const alice = await call(ALICE, 'initializeDefault', {}) as { readonly workspace: { readonly workspaceId: WorkspaceId } }
    const bob = await call(BOB, 'initializeDefault', {}) as { readonly workspace: { readonly workspaceId: WorkspaceId } }
    await expect(call(BOB, 'rename', {
      request: { workspaceId: alice.workspace.workspaceId, title: 'taken' },
    })).rejects.toMatchObject({ code: 'remote-access/denied' })
    await expect(call(BOB, 'delete', {
      request: { workspaceId: alice.workspace.workspaceId },
    })).rejects.toMatchObject({ code: 'remote-access/denied' })
    await expect(call(ALICE, 'insertBefore', {
      request: { workspaceId: alice.workspace.workspaceId, beforeWorkspaceId: bob.workspace.workspaceId },
    })).rejects.toMatchObject({ code: 'remote-access/denied' })
    expect(ctx.get('cryptoTenants')!.workspaceOwner(alice.workspace.workspaceId)).toBe(ALICE.userId)
  })

  it('removes ownership with the Workspace registration and keeps filters scoped to the caller', async () => {
    const { ctx, call } = await harness()
    const alice = await call(ALICE, 'initializeDefault', {}) as { readonly workspace: { readonly workspaceId: WorkspaceId } }
    const bob = await call(BOB, 'initializeDefault', {}) as { readonly workspace: { readonly workspaceId: WorkspaceId } }
    const tenant = ctx.get('cryptoTenants')!
    await call(ALICE, 'delete', { request: { workspaceId: alice.workspace.workspaceId } })
    expect(tenant.workspaceOwner(alice.workspace.workspaceId)).toBeUndefined()
    expect(ctx.workspaceRegistry.get(alice.workspace.workspaceId)).toBeUndefined()
    expect(ctx.workspaceRegistry.get(bob.workspace.workspaceId)).toBeDefined()
  })

  it('streams only the caller owned Workspaces in the follow baseline', async () => {
    const { ctx, call } = await harness()
    const alice = await call(ALICE, 'initializeDefault', {}) as { readonly workspace: { readonly workspaceId: WorkspaceId } }
    const bob = await call(BOB, 'initializeDefault', {}) as { readonly workspace: { readonly workspaceId: WorkspaceId } }
    const abort = new AbortController()
    const stream = await ctx.typertGateway.stream({
      peer: peer(ctx, ALICE, 'alice-workspace-follow'),
      namespace: 'workspace',
      method: 'follow',
      args: {},
      signal: abort.signal,
    })
    const iterator = stream[Symbol.asyncIterator]()
    const baseline = await iterator.next()
    expect(baseline.value).toMatchObject({
      type: 'baseline',
      value: {
        items: [expect.objectContaining({ workspaceId: alice.workspace.workspaceId })],
        archivedSessionIds: [],
        pinnedSessionIds: [],
      },
    })
    expect((baseline.value as { readonly value: { readonly items: readonly { readonly workspaceId: WorkspaceId }[] } }).value.items)
      .not.toContainEqual(expect.objectContaining({ workspaceId: bob.workspace.workspaceId }))
    abort.abort()
    await iterator.return?.()
  })
})
