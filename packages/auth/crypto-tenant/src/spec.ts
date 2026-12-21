/** Durable ownership registry domain declaration. */
import { z } from 'zod'
import type { SessionId } from '@deepseek-ai/dsh-session/types'
import { defineDomain, domainTable } from '@deepseek-ai/dsh-storage-domain'
import { CRYPTO_USER_ID_PATTERN } from '@deepseek-ai/dsh-typert-protocol'
import type { WorkspaceId } from '@deepseek-ai/dsh-workspace/types'

/** Durable ownership of one Session or Workspace registration. */
export const tenantOwnershipRecord = z.object({
  userId: z.string().regex(CRYPTO_USER_ID_PATTERN),
  createdAt: z.number().int().nonnegative(),
}).strict()

/** One durable ownership record. */
export type TenantOwnershipRecord = z.infer<typeof tenantOwnershipRecord>

/** Storage domain holding Session and Workspace ownership by stable Crypto user id. */
export const cryptoTenantDomainSpec = defineDomain({
  name: 'crypto_tenant',
  version: 1,
  tables: {
    sessions: domainTable<SessionId, TenantOwnershipRecord>(tenantOwnershipRecord),
    workspaces: domainTable<WorkspaceId, TenantOwnershipRecord>(tenantOwnershipRecord),
  },
})
