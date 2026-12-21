import { createHash } from 'node:crypto'
import { mkdir, mkdtemp, realpath, rm, symlink } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import type { Agent } from '@deepseek-ai/dsh-agent'
import RemoteAccessService from '@deepseek-ai/dsh-api-remote-access'
import type { SessionId } from '@deepseek-ai/dsh-session'
import Storage from '@deepseek-ai/dsh-storage'
import { DomainFacility } from '@deepseek-ai/dsh-storage-domain'
import type { WorkspaceId } from '@deepseek-ai/dsh-workspace/types'
import { cryptoUserOf, type CryptoUserPrincipal } from '@deepseek-ai/dsh-typert-protocol'
import CryptoTenants, {
  CRYPTO_USER_DENIED_EXAMPLES,
  CryptoTenantError,
  assertCryptoUserId,
  resolveConfig,
} from '../src/index.ts'
import {
  MemoryMediaPool,
  MemoryStorageBackend,
} from '../../../storage/storage-domain/tests/helpers/memory-backend.ts'

const contexts: Context[] = []
const directories: string[] = []

function cryptoUserId(subject: string): string {
  return createHash('sha256').update(subject, 'utf8').digest('hex')
}

function cryptoUserPrincipal(identity: { readonly subject: string; readonly displayName?: string }): CryptoUserPrincipal {
  return {
    kind: 'crypto-user',
    userId: cryptoUserId(identity.subject),
    subject: identity.subject,
    ...(identity.displayName === undefined ? {} : { displayName: identity.displayName }),
  }
}

afterEach(async () => {
  vi.unstubAllEnvs()
  await Promise.all(contexts.splice(0).map(ctx => ctx.fiber.dispose()))
  await Promise.all(directories.splice(0).map(root => rm(root, { recursive: true, force: true })))
})

function sid(value: string): SessionId {
  return value as SessionId
}

function wid(value: string): WorkspaceId {
  return value as WorkspaceId
}

async function harness(root?: string, pool?: MemoryMediaPool): Promise<{
  readonly ctx: Context
  readonly root: string
  readonly tenantsRoot: string
  readonly pool: MemoryMediaPool
}> {
  const directory = root ?? await mkdtemp(join(tmpdir(), 'dsh-crypto-tenant-'))
  if (root === undefined) directories.push(directory)
  const media = pool ?? new MemoryMediaPool()
  const ctx = new Context()
  contexts.push(ctx)
  await ctx.plugin(Storage)
  ctx.storage.backend.register('memory', new MemoryStorageBackend(media))
  const domain = new DomainFacility(ctx, { backend: 'memory', routes: {} })
  ctx.storage.mount('domain', domain)
  ctx.provide('storageDomain', domain)
  new RemoteAccessService(ctx)
  const tenantsRoot = join(directory, 'tenants')
  await ctx.plugin(CryptoTenants, { tenantsRoot }).await()
  return { ctx, root: directory, tenantsRoot, pool: media }
}

describe('Crypto tenant identity and workspace roots', () => {
  it('derives stable collision-resistant ids that are valid single path segments', () => {
    const alice = cryptoUserId('subject/alice')
    const bob = cryptoUserId('subject/bob')
    expect(alice).toMatch(/^[0-9a-f]{64}$/u)
    expect(alice).not.toBe(bob)
    expect(cryptoUserId('subject/alice')).toBe(alice)
    expect(() => assertCryptoUserId('../alice')).toThrow(CryptoTenantError)
    expect(cryptoUserOf(undefined)).toBeUndefined()
    const principal = cryptoUserPrincipal({ subject: 'subject/alice', displayName: 'Alice' })
    expect(principal).toEqual({
      kind: 'crypto-user',
      userId: alice,
      subject: 'subject/alice',
      displayName: 'Alice',
    })
  })

  it('creates only the selected user workspace under the configured root', async () => {
    const h = await harness()
    const alice = cryptoUserId('alice')
    const bob = cryptoUserId('bob')
    const tenant = h.ctx.get('cryptoTenants')!
    expect(tenant.workspaceRoot(alice)).toBe(join(await realpath(h.tenantsRoot), alice, 'workspace'))
    const root = await tenant.ensureWorkspaceRoot(alice)
    await mkdir(join(root, 'project'), { recursive: true })
    await expect(tenant.containPath(alice, join(root, 'project'))).resolves.toBe(join(root, 'project'))
    await expect(tenant.containPath(bob, join(root, 'project'))).rejects.toMatchObject({
      code: 'CRYPTO_TENANT_OUTSIDE_ROOT',
    })
  })

  it('resolves the default under the harness home and rejects invalid roots and user ids', () => {
    const root = '/tmp/crypto-tenant-home'
    vi.stubEnv('CRYPTO_HOME', root)
    expect(resolveConfig({})).toEqual({ tenantsRoot: join(root, 'tenants') })
    expect(() => resolveConfig({ tenantsRoot: 'relative/tenants' }, 'linux'))
      .toThrow(expect.objectContaining({ code: 'CRYPTO_TENANT_INVALID_CONFIG' }))
    expect(() => resolveConfig({ tenantsRoot: '/tmp/bad\u0000root' }, 'linux'))
      .toThrow(expect.objectContaining({ code: 'CRYPTO_TENANT_INVALID_CONFIG' }))
  })

  it.skipIf(process.platform === 'win32')('refuses a symlinked tenant or workspace directory', async () => {
    const h = await harness()
    const outside = join(h.root, 'outside')
    await mkdir(outside)
    const alice = cryptoUserId('alice')
    await symlink(outside, join(h.tenantsRoot, alice), 'dir')
    await expect(h.ctx.get('cryptoTenants')!.ensureWorkspaceRoot(alice)).rejects.toMatchObject({
      code: 'CRYPTO_TENANT_INVALID_PATH',
    })
  })
})

describe('Crypto tenant ownership registry', () => {
  it('persists Session and Workspace ownership across restart and removes records explicitly', async () => {
    const root = await mkdtemp(join(tmpdir(), 'dsh-crypto-tenant-restart-'))
    directories.push(root)
    const pool = new MemoryMediaPool()
    const first = await harness(root, pool)
    const alice = cryptoUserId('alice')
    const bob = cryptoUserId('bob')
    const session = sid('session-a')
    const workspace = wid('workspace-a')
    const tenants = first.ctx.get('cryptoTenants')!
    await tenants.assignSessionOwner(session, alice)
    await tenants.assignWorkspaceOwner(workspace, alice)
    await expect(tenants.assignSessionOwner(session, bob)).rejects.toMatchObject({
      code: 'CRYPTO_TENANT_OWNER_CONFLICT',
    })
    expect(tenants.sessionOwner(session)).toBe(alice)
    expect(tenants.ownsSession(session, alice)).toBe(true)
    expect(tenants.ownsSession(session, bob)).toBe(false)
    expect(tenants.sessionIds(alice)).toEqual([session])
    expect(tenants.workspaceIds(alice)).toEqual([workspace])

    await first.ctx.fiber.dispose()
    contexts.splice(contexts.indexOf(first.ctx), 1)
    const restarted = await harness(root, pool)
    expect(restarted.ctx.get('cryptoTenants')!.sessionOwner(session)).toBe(alice)
    expect(restarted.ctx.get('cryptoTenants')!.workspaceOwner(workspace)).toBe(alice)
    await restarted.ctx.get('cryptoTenants')!.removeSessionOwner(session, alice)
    await restarted.ctx.get('cryptoTenants')!.removeWorkspaceOwner(workspace, alice)
    expect(restarted.ctx.get('cryptoTenants')!.sessionOwner(session)).toBeUndefined()
    expect(restarted.ctx.get('cryptoTenants')!.workspaceOwner(workspace)).toBeUndefined()
  })

  it('fails startup instead of granting access from a malformed ownership record', async () => {
    const root = await mkdtemp(join(tmpdir(), 'dsh-crypto-tenant-corrupt-'))
    directories.push(root)
    const pool = new MemoryMediaPool()
    pool.media.set('crypto_tenant', {
      tables: new Map([['sessions', new Map([['session-corrupt', { userId: '../escape', createdAt: 1 }]])]]),
      global: null,
    })
    pool.versions.set('crypto_tenant', 1)
    await expect(harness(root, pool)).rejects.toMatchObject({ code: 'invalid-record' })
  })

  it('inherits ownership from a parent Session when an Agent is announced', async () => {
    const h = await harness()
    const alice = cryptoUserId('alice')
    const parent = sid('session-parent')
    const child = sid('session-child')
    await h.ctx.get('cryptoTenants')!.assignSessionOwner(parent, alice)
    const agent = {
      id: child,
      session: { id: child, header: { parentSession: parent } },
    } as never
    await h.ctx.serial('agent/created', { agent: agent as Agent, source: 'startup' })
    expect(h.ctx.get('cryptoTenants')!.sessionOwner(child)).toBe(alice)
  })
})

describe('Crypto user Remote access policy', () => {
  it('binds only owned resources, exposes safe bootstrap reads, and denies owner-only actions', async () => {
    const h = await harness()
    const alice = cryptoUserPrincipal({ subject: 'alice', displayName: 'Alice' })
    const bob = cryptoUserPrincipal({ subject: 'bob', displayName: 'Bob' })
    const sessions = [sid('session-a1'), sid('session-a2'), sid('session-b')]
    const workspaces = [wid('workspace-a'), wid('workspace-b')]
    const tenants = h.ctx.get('cryptoTenants')!
    await tenants.assignSessionOwner(sessions[0]!, alice.userId)
    await tenants.assignSessionOwner(sessions[1]!, alice.userId)
    await tenants.assignSessionOwner(sessions[2]!, bob.userId)
    await tenants.assignWorkspaceOwner(workspaces[0]!, alice.userId)
    await tenants.assignWorkspaceOwner(workspaces[1]!, bob.userId)

    const access = h.ctx.remoteAccess
    expect(access.decide({
      principal: alice,
      action: 'session/prompt',
      resources: [{ kind: 'session', id: sessions[0]! }],
    })).toEqual({ kind: 'allow' })
    expect(access.decide({
      principal: alice,
      action: 'session/prompt',
      resources: [{ kind: 'session', id: sessions[2]! }],
    })).toEqual({ kind: 'deny', reason: 'not-owned' })
    expect(access.decide({
      principal: bob,
      action: 'workspace/rename',
      resources: [{ kind: 'workspace', id: workspaces[0]! }],
    })).toEqual({ kind: 'deny', reason: 'not-owned' })
    expect(access.decide({
      principal: alice,
      action: 'terminal/attach',
      resources: [{ kind: 'session', id: sessions[2]! }],
    })).toEqual({ kind: 'deny', reason: 'not-owned' })
    expect(access.decide({
      principal: alice,
      action: 'terminal/attach',
      resources: [{ kind: 'session', id: sessions[0]! }],
    })).toEqual({ kind: 'allow' })
    expect(access.decide({
      principal: alice,
      action: 'workspace/create',
      resources: [{ kind: 'global' }],
    })).toEqual({ kind: 'allow' })
    expect(access.decide({
      principal: alice,
      action: 'workspace/insertSessionBefore',
      resources: [
        { kind: 'workspace', id: workspaces[0]! },
        { kind: 'session', id: sessions[0]! },
      ],
    })).toEqual({ kind: 'allow' })
    expect(access.decide({
      principal: alice,
      action: 'workspace/insertSessionBefore',
      resources: [
        { kind: 'workspace', id: workspaces[0]! },
        { kind: 'session', id: sessions[2]! },
      ],
    })).toEqual({ kind: 'deny', reason: 'not-owned' })

    for (const action of CRYPTO_USER_DENIED_EXAMPLES) {
      expect(access.decide({
        principal: alice,
        action,
        resources: [{ kind: 'global' }],
      })).toEqual({ kind: 'deny', reason: 'not-allowed' })
    }
    expect(access.decide({
      principal: { kind: 'owner' },
      action: 'settings/mutate',
      resources: [{ kind: 'global' }],
    })).toEqual({ kind: 'allow' })

    const snapshot = access.snapshotFor(alice)
    expect(snapshot).toMatchObject({ type: 'baseline', owner: false })
    if (snapshot.type !== 'baseline' || snapshot.owner) throw new Error('expected a non-owner baseline')
    expect(snapshot.grants.map(grant => grant.resource)).toEqual([
      { kind: 'global' },
      { kind: 'session', id: sessions[0] },
      { kind: 'session', id: sessions[1] },
      { kind: 'workspace', id: workspaces[0] },
    ])
    const sessionGrant = snapshot.grants.find(grant => grant.resource.kind === 'session')
    expect(sessionGrant?.actions).toEqual(expect.arrayContaining([
      'session/prompt',
      'session/fork',
      'session/attachment',
      'fileUploads/upload',
      'session/export',
      'workspaceFiles/read',
      'terminal/attach',
    ]))
    expect(sessionGrant?.actions).not.toContain('settings/mutate')
  })
})
