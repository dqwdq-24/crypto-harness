/**
 * Durable multi-user ownership, per-user workspace roots, and the Remote access
 * policy for Crypto Auth browser users.
 * @module @deepseek-ai/dsh-crypto-tenant
 */

import { lstat, mkdir, realpath } from 'node:fs/promises'
import { join, posix, win32 } from 'node:path'
import { Context, Service } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-agent'
import type {} from '@deepseek-ai/dsh-api-remote-access'
import type { SessionId } from '@deepseek-ai/dsh-session/types'
import type { Domain, KvTable } from '@deepseek-ai/dsh-storage-domain'
import type { WorkspaceId } from '@deepseek-ai/dsh-workspace/types'
import { createCryptoUserPolicy } from './access-policy.ts'
import { Config as ConfigSchema, resolveConfig, type Config, type ResolvedConfig } from './config.ts'
import { CryptoTenantError } from './error.ts'
import { assertCryptoUserId } from './principal.ts'
import { cryptoTenantDomainSpec, type TenantOwnershipRecord } from './spec.ts'

export * from './access-policy.ts'
export { Config, resolveConfig } from './config.ts'
export type { Config as CryptoTenantConfig, ResolvedConfig } from './config.ts'
export { CryptoTenantError } from './error.ts'
export type { CryptoTenantErrorCode } from './error.ts'
export { assertCryptoUserId } from './principal.ts'
export { CRYPTO_USER_ID_PATTERN, cryptoUserOf } from '@deepseek-ai/dsh-typert-protocol'
export type { CryptoUserPrincipal } from '@deepseek-ai/dsh-typert-protocol'
export { cryptoTenantDomainSpec, tenantOwnershipRecord } from './spec.ts'
export type { TenantOwnershipRecord } from './spec.ts'

declare module '@deepseek-ai/cordis' {
  interface Context {
    /** Durable per-user ownership and workspace-root enforcement for Crypto Auth users. */
    cryptoTenants: CryptoTenants
  }
}

declare module '@deepseek-ai/dsh-typert-protocol' {
  interface RemoteErrorDetailsMap {
    /** The caller attempted to use a path outside its tenant workspace root. */
    'crypto-tenant/outside-root': { readonly path: string }
    /** A crypto-user operation requires the tenant service, but no tenant service is mounted. */
    'crypto-tenant/unavailable': Record<string, never>
  }
}

type OwnerTable = KvTable<string, TenantOwnershipRecord>

function isMissing(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'code' in error && error.code === 'ENOENT'
}

function isExisting(error: unknown): boolean {
  return typeof error === 'object' && error !== null && 'code' in error && error.code === 'EEXIST'
}

function paths(platform: NodeJS.Platform): typeof posix {
  return platform === 'win32' ? win32 : posix
}

function inside(root: string, candidate: string, platform: NodeJS.Platform): boolean {
  const pathApi = paths(platform)
  const value = pathApi.relative(root, candidate)
  return value === '' || (value !== '..' && !value.startsWith(`..${pathApi.sep}`) && !pathApi.isAbsolute(value))
}

/**
 * Resolve a path that may not exist yet while following every existing symlink in its ancestry.
 * @param candidate - absolute candidate path.
 * @param pathApi - platform path operations.
 * @returns the candidate with its nearest existing ancestor replaced by its real path.
 */
async function resolvePotential(candidate: string, pathApi: typeof posix): Promise<string> {
  const missing: string[] = []
  let cursor = candidate
  for (;;) {
    try {
      const existing = await realpath(cursor)
      return pathApi.join(existing, ...missing.reverse())
    } catch (error) {
      if (!isMissing(error)) throw error
      const parent = pathApi.dirname(cursor)
      if (parent === cursor) throw error
      missing.push(pathApi.basename(cursor))
      cursor = parent
    }
  }
}

/**
 * Durable owner registry, safe per-user workspace roots, and the `crypto-user` Remote policy.
 * Lists and snapshots read ownership synchronously from the opened storage domain;
 * assignments serialize so two callers cannot replace an existing owner.
 */
export class CryptoTenants extends Service {
  static inject = ['storageDomain', 'remoteAccess']
  static Config = ConfigSchema

  private readonly config: ResolvedConfig
  private canonicalRoot: string
  private sessions!: OwnerTable
  private workspaces!: OwnerTable
  private operationTail: Promise<void> = Promise.resolve()

  /**
   * Validate deployment configuration before opening durable state.
   * @param ctx - Host context.
   * @param input - optional absolute tenant root.
   */
  constructor(ctx: Context, input: Config = {}) {
    super(ctx, 'cryptoTenants')
    this.config = resolveConfig(input)
    this.canonicalRoot = this.config.tenantsRoot
  }

  /** Open the durable registry, publish the access policy, and inherit parent ownership for derived Sessions. */
  protected async [Service.init](): Promise<void> {
    await mkdir(this.config.tenantsRoot, { recursive: true })
    this.canonicalRoot = await realpath(this.config.tenantsRoot)
    const domain: Domain<typeof cryptoTenantDomainSpec> = await this.ctx.storageDomain.open(cryptoTenantDomainSpec)
    this.ctx.effect(() => () => domain.close(), 'crypto-tenant: ownership domain')
    this.sessions = domain.table('sessions')
    this.workspaces = domain.table('workspaces')
    this.ctx.remoteAccess.registerPolicy('crypto-user', createCryptoUserPolicy({
      sessionIds: userId => this.sessionIds(userId),
      workspaceIds: userId => this.workspaceIds(userId),
    }))
    this.ctx.on('agent/created', async ({ agent }) => {
      const parent = agent.session.header.parentSession
      if (parent === undefined) return
      const owner = this.sessions.get(parent)
      if (owner !== undefined) await this.assignSessionOwner(agent.session.id, owner.userId)
    })
  }

  /**
   * Read the configured tenant root.
   * @returns the canonical absolute directory containing every user tenant.
   */
  get root(): string {
    return this.canonicalRoot
  }

  /**
   * Return the workspace root path for one user without creating it.
   * @param userId - validated derived user id.
   * @returns the absolute `<tenantsRoot>/<userId>/workspace` path.
   */
  workspaceRoot(userId: string): string {
    return join(this.canonicalRoot, assertCryptoUserId(userId), 'workspace')
  }

  /**
   * Create and canonicalize one user's tenant and workspace directories.
   * Existing symlinks and non-directory entries at either level are refused.
   * @param userId - validated derived user id.
   * @returns the canonical workspace root.
   */
  async ensureWorkspaceRoot(userId: string): Promise<string> {
    const segment = assertCryptoUserId(userId)
    const tenant = join(this.canonicalRoot, segment)
    await this.ensureDirectoryUnder(this.canonicalRoot, tenant)
    const workspace = join(tenant, 'workspace')
    return await this.ensureDirectoryUnder(tenant, workspace)
  }

  /**
   * Resolve one host path and require it to stay inside the user's workspace root.
   * Existing symlinks are followed before containment; a missing path resolves
   * through its nearest existing ancestor so symlinked parents cannot escape.
   * @param userId - validated derived user id.
   * @param path - fully qualified candidate path.
   * @param mustExist - whether every path component must already exist.
   * @returns the canonical contained path.
   * @throws {CryptoTenantError} when the path is relative, escapes, or a symlinked tenant directory is used.
   */
  async containPath(userId: string, path: string, mustExist: boolean = true): Promise<string> {
    const root = await this.ensureWorkspaceRoot(userId)
    const pathApi = paths(process.platform)
    if (path.includes('\0') || !pathApi.isAbsolute(path)) {
      throw new CryptoTenantError(
        'The tenant path must be fully qualified and must not contain NUL bytes.',
        'CRYPTO_TENANT_INVALID_PATH',
      )
    }
    let canonical: string
    try {
      canonical = mustExist ? await realpath(path) : await resolvePotential(pathApi.resolve(path), pathApi)
    } catch (cause) {
      throw new CryptoTenantError(
        'The tenant path could not be resolved. Confirm that the directory exists and is accessible.',
        'CRYPTO_TENANT_INVALID_PATH',
        { cause },
      )
    }
    if (!inside(root, canonical, process.platform)) {
      throw new CryptoTenantError(
        'The path is outside your Crypto Harness workspace. Choose a path inside your tenant workspace.',
        'CRYPTO_TENANT_OUTSIDE_ROOT',
      )
    }
    return canonical
  }

  /**
   * Test an already canonical path against the user's canonical workspace root.
   * @param userId - validated derived user id.
   * @param path - canonical path from a filesystem provider.
   * @returns whether the path is the workspace root or one of its descendants.
   */
  containsCanonicalPath(userId: string, path: string): boolean {
    return inside(this.workspaceRoot(userId), paths(process.platform).resolve(path), process.platform)
  }

  /**
   * Follow an existing path and test whether it remains inside the user's workspace root.
   * @param userId - validated derived user id.
   * @param path - existing path whose symlinks should be resolved.
   * @returns true only when the canonical target is contained.
   */
  async containsExistingPath(userId: string, path: string): Promise<boolean> {
    try {
      return this.containsCanonicalPath(userId, await realpath(path))
    } catch (_pathUnavailable) {
      // Missing, unreadable, or broken-link candidates are not enterable picker rows.
      return false
    }
  }

  /**
   * Read the owner of one Session.
   * @param sessionId - Session identity.
   * @returns the owning user id, or `undefined` for an unowned legacy or owner-created Session.
   */
  sessionOwner(sessionId: SessionId): string | undefined {
    return this.sessions.get(sessionId)?.userId
  }

  /**
   * Read the owner of one Workspace registration.
   * @param workspaceId - Workspace identity.
   * @returns the owning user id, or `undefined` for an unowned Workspace.
   */
  workspaceOwner(workspaceId: WorkspaceId): string | undefined {
    return this.workspaces.get(workspaceId)?.userId
  }

  /**
   * Test whether one user owns a Session.
   * @param sessionId - Session identity.
   * @param userId - candidate user id.
   * @returns whether the durable owner is that user.
   */
  ownsSession(sessionId: SessionId, userId: string): boolean {
    return this.sessionOwner(sessionId) === userId
  }

  /**
   * Test whether one user owns a Workspace.
   * @param workspaceId - Workspace identity.
   * @param userId - candidate user id.
   * @returns whether the durable owner is that user.
   */
  ownsWorkspace(workspaceId: WorkspaceId, userId: string): boolean {
    return this.workspaceOwner(workspaceId) === userId
  }

  /**
   * List the Session identities owned by one user.
   * @param userId - validated user id.
   * @returns owned Session ids in registry order.
   */
  sessionIds(userId: string): readonly SessionId[] {
    const owner = assertCryptoUserId(userId)
    return [...this.sessions.entries()].filter(([, record]) => record.userId === owner).map(([id]) => id as SessionId)
  }

  /**
   * List the Workspace identities owned by one user.
   * @param userId - validated user id.
   * @returns owned Workspace ids in registry order.
   */
  workspaceIds(userId: string): readonly WorkspaceId[] {
    const owner = assertCryptoUserId(userId)
    return [...this.workspaces.entries()].filter(([, record]) => record.userId === owner).map(([id]) => id as WorkspaceId)
  }

  /**
   * Durably assign a Session to one user. Reassigning to the same user is idempotent.
   * @param sessionId - Session identity.
   * @param userId - owning user id.
   * @throws {CryptoTenantError} code `CRYPTO_TENANT_OWNER_CONFLICT` when another user already owns it.
   */
  assignSessionOwner(sessionId: SessionId, userId: string): Promise<void> {
    return this.assign(this.sessions, sessionId, userId, 'Session')
  }

  /**
   * Durably assign a Workspace to one user. Reassigning to the same user is idempotent.
   * @param workspaceId - Workspace identity.
   * @param userId - owning user id.
   * @throws {CryptoTenantError} code `CRYPTO_TENANT_OWNER_CONFLICT` when another user already owns it.
   */
  assignWorkspaceOwner(workspaceId: WorkspaceId, userId: string): Promise<void> {
    return this.assign(this.workspaces, workspaceId, userId, 'Workspace')
  }

  /**
   * Remove a Session ownership record after authoritative Session deletion.
   * @param sessionId - deleted Session identity.
   * @param userId - optional expected owner; an unexpected owner is left intact.
   * @returns whether an ownership record was removed.
   */
  removeSessionOwner(sessionId: SessionId, userId?: string): Promise<boolean> {
    return this.remove(this.sessions, sessionId, userId)
  }

  /**
   * Remove a Workspace ownership record after authoritative registration deletion.
   * @param workspaceId - deleted Workspace identity.
   * @param userId - optional expected owner; an unexpected owner is left intact.
   * @returns whether an ownership record was removed.
   */
  removeWorkspaceOwner(workspaceId: WorkspaceId, userId?: string): Promise<boolean> {
    return this.remove(this.workspaces, workspaceId, userId)
  }

  private async ensureDirectoryUnder(parent: string, path: string): Promise<string> {
    let entry
    try {
      entry = await lstat(path)
    } catch (error) {
      if (!isMissing(error)) throw error
      try {
        await mkdir(path)
      } catch (mkdirError) {
        if (!isExisting(mkdirError)) throw mkdirError
      }
      entry = await lstat(path)
    }
    if (entry.isSymbolicLink() || !entry.isDirectory()) {
      throw new CryptoTenantError(
        'A Crypto tenant directory path is occupied by a symlink or non-directory entry.',
        'CRYPTO_TENANT_INVALID_PATH',
      )
    }
    const canonical = await realpath(path)
    if (!inside(parent, canonical, process.platform)) {
      throw new CryptoTenantError(
        'A Crypto tenant directory resolves outside its parent directory.',
        'CRYPTO_TENANT_OUTSIDE_ROOT',
      )
    }
    return canonical
  }

  private assign(
    table: OwnerTable,
    id: string,
    userId: string,
    kind: 'Session' | 'Workspace',
  ): Promise<void> {
    const owner = assertCryptoUserId(userId)
    return this.serialize(async () => {
      const current = table.get(id)
      if (current?.userId === owner) return
      if (current !== undefined) {
        throw new CryptoTenantError(
          `${kind} "${id}" already belongs to another Crypto user.`,
          'CRYPTO_TENANT_OWNER_CONFLICT',
        )
      }
      await table.put(id, { userId: owner, createdAt: Date.now() })
      this.ctx.remoteAccess.invalidate()
    })
  }

  private remove(table: OwnerTable, id: string, expectedUserId?: string): Promise<boolean> {
    return this.serialize(async () => {
      const current = table.get(id)
      if (current === undefined) return false
      if (expectedUserId !== undefined && current.userId !== expectedUserId) return false
      const removed = await table.delete(id)
      if (removed) this.ctx.remoteAccess.invalidate()
      return removed
    })
  }

  private serialize<T>(operation: () => Promise<T>): Promise<T> {
    const result = this.operationTail.then(operation)
    this.operationTail = result.then(() => undefined, () => undefined)
    return result
  }
}

export default CryptoTenants
