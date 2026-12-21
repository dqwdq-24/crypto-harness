import { mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import { brandString } from '@deepseek-ai/dsh-brand'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import type { AttachmentId, ImageAttachmentRef } from '@deepseek-ai/dsh-attachment'
import TypertGatewayService from '@deepseek-ai/dsh-api-gateway'
import RemoteAccessService from '@deepseek-ai/dsh-api-remote-access'
import CryptoTenants from '@deepseek-ai/dsh-crypto-tenant'
import { createUserMessage } from '@deepseek-ai/dsh-llm'
import type { SessionId } from '@deepseek-ai/dsh-session'
import Storage from '@deepseek-ai/dsh-storage'
import { DomainFacility } from '@deepseek-ai/dsh-storage-domain'
import type { CryptoUserPrincipal, PeerId, PeerScope } from '@deepseek-ai/dsh-typert-protocol'
import TypertRegistry from '@deepseek-ai/dsh-typert-registry'
import { ApiSessionList } from '../src/list.ts'
import { createSessionTestController } from './test-remote.ts'
import {
  MemoryMediaPool,
  MemoryStorageBackend,
} from '../../../storage/storage-domain/tests/helpers/memory-backend.ts'

const contexts: Context[] = []
const roots: string[] = []
const ALICE: CryptoUserPrincipal = { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice', displayName: 'Alice' }
const BOB: CryptoUserPrincipal = { kind: 'crypto-user', userId: 'b'.repeat(64), subject: 'bob', displayName: 'Bob' }
const OWNER = { kind: 'owner' } as const

afterEach(async () => {
  vi.restoreAllMocks()
  await Promise.all(contexts.splice(0).map(ctx => ctx.fiber.dispose()))
  await Promise.all(roots.splice(0).map(root => rm(root, { recursive: true, force: true })))
})

function sid(value: string): SessionId {
  return brandString<SessionId>(value)
}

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
  const root = await mkdtemp(join(tmpdir(), 'dsh-crypto-session-isolation-'))
  roots.push(root)
  const ctx = new Context()
  contexts.push(ctx)
  await ctx.plugin(TypertRegistry)
  await mountAgentLoopTestDependencies(ctx)
  const loop = await mountAgentLoopTestHarness(ctx)
  await ctx.plugin(Storage)
  ctx.storage.backend.register('memory', new MemoryStorageBackend(new MemoryMediaPool()))
  const domain = new DomainFacility(ctx, { backend: 'memory', routes: {} })
  ctx.storage.mount('domain', domain)
  ctx.provide('storageDomain', domain)
  new RemoteAccessService(ctx)
  await ctx.plugin(CryptoTenants, { tenantsRoot: join(root, 'tenants') }).await()
  ctx.provide('workspaceRegistry', {
    get: () => undefined,
    list: () => [],
    archivedSessionIds: [],
  } as never)
  await createSessionTestController(ctx, {
    defaultModelSelection: () => ({ provider: 'mock', model: 'mock' }),
    cwd: root,
  })
  await ctx.plugin(TypertGatewayService)
  const call = (
    principal: PeerScope['principal'],
    namespace: string,
    method: string,
    args: Readonly<Record<string, unknown>>,
  ): Promise<unknown> => ctx.typertGateway.invoke({
    peer: peer(ctx, principal, `peer-${namespace}-${method}-${principal.kind}`),
    namespace,
    method,
    args,
  })
  return { ctx, loop, root, call }
}

describe('Crypto user Session ownership isolation', () => {
  it('owns Remote-created Sessions, hides foreign and unowned rows, and filters search results', async () => {
    const { ctx, loop, call } = await harness()
    const alice = await call(ALICE, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const bob = await call(BOB, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const legacy = await loop.create(sid('legacy-unowned'), {}, { cwd: ctx.get('cryptoTenants')!.workspaceRoot(ALICE.userId) })
    const tenants = ctx.get('cryptoTenants')!
    expect(tenants.sessionOwner(alice.sessionId)).toBe(ALICE.userId)
    expect(tenants.sessionOwner(bob.sessionId)).toBe(BOB.userId)
    expect(tenants.sessionOwner(legacy.id)).toBeUndefined()
    expect(ctx.sessions.get(alice.sessionId)?.header.cwd).toBe(tenants.workspaceRoot(ALICE.userId))
    expect(ctx.sessions.get(bob.sessionId)?.header.cwd).toBe(tenants.workspaceRoot(BOB.userId))
    const outside = join(tenants.workspaceRoot(ALICE.userId), '..', '..', 'outside')
    await expect(call(BOB, 'session', 'create', { request: { cwd: outside } })).rejects.toMatchObject({
      code: 'crypto-tenant/outside-root',
    })

    const rows = async (principal: PeerScope['principal']): Promise<SessionId[]> => {
      const value = await call(principal, 'session', 'list', { _request: {} }) as {
        readonly items: readonly { readonly sessionId: SessionId }[]
      }
      return value.items.map(item => item.sessionId)
    }
    await expect(rows(ALICE)).resolves.toEqual([alice.sessionId])
    await expect(rows(BOB)).resolves.toEqual([bob.sessionId])
    await expect(rows(OWNER)).resolves.toEqual(expect.arrayContaining([
      alice.sessionId,
      bob.sessionId,
      legacy.id,
    ]))

    vi.spyOn(ApiSessionList.prototype, 'search').mockResolvedValue({
      items: [
        { sessionId: alice.sessionId, snippet: 'alice private text' },
        { sessionId: bob.sessionId, snippet: 'bob private text' },
      ],
      hasMore: false,
    })
    const aliceSearch = await call(ALICE, 'session', 'search', { request: { query: 'private' } }) as {
      readonly items: readonly { readonly sessionId: SessionId }[]
    }
    expect(aliceSearch.items.map(item => item.sessionId)).toEqual([alice.sessionId])

    const history = await call(OWNER, 'session', 'page', {
      request: { address: { kind: 'session', sessionId: alice.sessionId }, throughSeq: -1 },
    })
    expect(history).toBeDefined()
  })

  it('denies foreign Session read, prompt, fork, rename, model selection, attachment, and queue calls', async () => {
    const { call } = await harness()
    const alice = await call(ALICE, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const bob = await call(BOB, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const foreign = [
      ['projections', { request: { sessionId: alice.sessionId } }],
      ['prompt', { request: {
        requestId: 'foreign-prompt',
        sessionId: alice.sessionId,
        mode: 'queue',
        content: [{ type: 'text', text: 'read Alice' }],
      } }],
      ['fork', { request: { sessionId: alice.sessionId } }],
      ['rename', { request: { sessionId: alice.sessionId, title: 'taken' } }],
      ['selectModel', { request: { sessionId: alice.sessionId, provider: 'mock', model: 'mock' } }],
      ['attachment', { request: { sessionId: alice.sessionId, attachment: {
        attachmentId: 'sha256:foreign', mediaType: 'image/png', bytes: 1, width: 1, height: 1,
      } } }],
      ['updateQueue', { request: {
        sessionId: alice.sessionId, itemId: 'foreign-item', action: { kind: 'remove' },
      } }],
      ['create', { request: { sessionId: alice.sessionId } }],
    ] as const
    for (const [method, args] of foreign) {
      await expect(call(BOB, 'session', method, args)).rejects.toMatchObject({
        code: 'remote-access/denied',
      })
    }
    const bobEvents = await call(BOB, 'session', 'page', {
      request: { address: { kind: 'session', sessionId: bob.sessionId }, throughSeq: -1 },
    })
    expect(bobEvents).toBeDefined()
  })

  it('gives an ordinary fork the source owner and keeps it invisible to the other user', async () => {
    const { ctx, call } = await harness()
    const created = await call(ALICE, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const source = ctx.agents.get(created.sessionId)
    if (source === undefined) throw new Error('created Session has no live Agent')
    source.session.append('turn/start', { turn: 1 })
    source.session.append('turn/end', { turn: 1, reason: { kind: 'completed' } })
    const child = await call(ALICE, 'session', 'fork', { request: { sessionId: created.sessionId } }) as {
      readonly sessionId: SessionId
    }
    expect(ctx.get('cryptoTenants')!.sessionOwner(child.sessionId)).toBe(ALICE.userId)
    const bobRows = await call(BOB, 'session', 'list', { _request: {} }) as {
      readonly items: readonly { readonly sessionId: SessionId }[]
    }
    expect(bobRows.items.map(item => item.sessionId)).not.toContain(child.sessionId)
  })

  it('rejects an attachment reference copied into another owned Session', async () => {
    const { ctx, call } = await harness()
    const alice = await call(ALICE, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const bob = await call(BOB, 'session', 'create', { request: {} }) as { readonly sessionId: SessionId }
    const attachment: ImageAttachmentRef = {
      attachmentId: brandString<AttachmentId>(`sha256:${'a'.repeat(64)}`),
      mediaType: 'image/png',
      bytes: 1,
      width: 1,
      height: 1,
    }
    const bobAgent = ctx.agents.get(bob.sessionId)
    if (bobAgent === undefined) throw new Error('Bob Session has no live Agent')
    bobAgent.session.append('user/message', createUserMessage({
      content: [{ type: 'image', attachment }],
      source: { kind: 'user' },
    }), { surfaceOp: 'append' })
    const readImage = vi.fn(async (ref: ImageAttachmentRef) => ({ ref, data: Uint8Array.of(1) }))
    Object.assign(ctx.attachments, { readImage })

    await expect(call(BOB, 'session', 'attachment', {
      request: { sessionId: bob.sessionId, attachment },
    })).resolves.toMatchObject({ attachment: { attachmentId: attachment.attachmentId }, data: 'AQ==' })
    await expect(call(ALICE, 'session', 'attachment', {
      request: { sessionId: alice.sessionId, attachment },
    })).rejects.toMatchObject({
      code: 'session/attachment-invalid',
      details: { reason: 'ATTACHMENT_NOT_IN_SESSION' },
    })
    expect(readImage).toHaveBeenCalledTimes(1)
  })
})
