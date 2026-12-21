/** Remote access policy for an ordinary authenticated Crypto Harness user. */
import type {
  RemoteAccessAction,
  RemoteAccessBinding,
  RemoteAccessPolicy,
  RemoteAccessRole,
} from '@deepseek-ai/dsh-api-remote-access/types'
import type { SessionId } from '@deepseek-ai/dsh-session/types'
import type { CryptoUserPrincipal } from '@deepseek-ai/dsh-typert-protocol'
import type { WorkspaceId } from '@deepseek-ai/dsh-workspace/types'

/** Synchronous ownership facts read on each access decision. */
export interface CryptoUserAccessFacts {
  /** @param userId - authenticated user id. @returns Sessions owned by that user. */
  readonly sessionIds: (userId: string) => readonly SessionId[]
  /** @param userId - authenticated user id. @returns Workspaces owned by that user. */
  readonly workspaceIds: (userId: string) => readonly WorkspaceId[]
}

/**
 * Safe global reads and bootstrap operations. Every list or follow method that
 * can observe per-user data filters its rows through the matching Session or
 * Workspace role below. Path-taking creation and picker calls are admitted here
 * only because their owning handlers enforce the caller's tenant root.
 */
export const CRYPTO_USER_GLOBAL_ROLE: RemoteAccessRole<'global'> = {
  name: 'crypto-user:global',
  resource: 'global',
  actions: [
    'commands/list',
    'cryptoAuth/refresh',
    'cryptoAuth/status',
    'directoryPicker/createDirectory',
    'directoryPicker/list',
    'llm/listConfigurableProviders',
    'llm/listProviders',
    'models/catalog',
    'productAnalytics/enabled',
    'productAnalytics/report',
    'productAnalytics/watchPolicy',
    'session/control',
    'session/create',
    'session/list',
    'session/search',
    'sessionStatus/follow',
    'workspace/create',
    'workspace/follow',
    'workspace/initializeDefault',
  ],
}

/**
 * Operations on one owned Session. Every action either reads that Session's
 * data or changes only Session-local state; none changes host-wide settings.
 * `workspace/follow` lets the Workspace stream retain this owned Session id.
 */
export const CRYPTO_USER_SESSION_ROLE: RemoteAccessRole<'session'> = {
  name: 'crypto-user:session',
  resource: 'session',
  actions: [
    'commands/list',
    'fileReferences/list',
    'fileUploads/upload',
    'goals/clear',
    'goals/complete',
    'goals/create',
    'goals/edit',
    'goals/get',
    'goals/pause',
    'goals/resume',
    'job/follow',
    'job/kill',
    'job/list',
    'session/attachment',
    'session/cancel',
    'session/control',
    'session/events',
    'session/export',
    'session/follow',
    'session/fork',
    'session/list',
    'session/observeEvent',
    'session/observeProjections',
    'session/observeState',
    'session/page',
    'session/projections',
    'session/prompt',
    'session/rename',
    'session/search',
    'session/selectModel',
    'session/state',
    'session/updateQueue',
    'session/wait',
    'sessionStatus/follow',
    'sessionStatus/mark',
    'skills/list',
    'subagents/interruptByUser',
    'subagents/prompt',
    'subagents/selectModelByUser',
    'terminal/attach',
    'terminal/close',
    'terminal/create',
    'terminal/environment',
    'terminal/handBack',
    'terminal/list',
    'terminal/rename',
    'terminal/retain',
    'terminal/shells',
    'terminal/watch',
    'toolResults/watch',
    'userQuestions/answer',
    'userQuestions/attachWait',
    'workspace/follow',
    'workspace/archiveSession',
    'workspace/insertSessionBefore',
    'workspace/pinSession',
    'workspace/unarchiveSession',
    'workspace/unpinSession',
    'workspaceFiles/changes',
    'workspaceFiles/list',
    'workspaceFiles/read',
    'workspaceFiles/readBytes',
    'workspaceFiles/search',
    'workspaceFiles/stat',
    'event:api-session/activity',
    'event:api-session/added',
    'event:api-session/error',
    'event:api-session/removed',
    'event:api-session/status',
  ],
}

/** Operations on one owned Workspace. `session/create` may place a new Session in it. */
export const CRYPTO_USER_WORKSPACE_ROLE: RemoteAccessRole<'workspace'> = {
  name: 'crypto-user:workspace',
  resource: 'workspace',
  actions: [
    'session/create',
    'workspace/archiveAllSessions',
    'workspace/delete',
    'workspace/follow',
    'workspace/insertBefore',
    'workspace/insertSessionBefore',
    'workspace/rename',
  ],
}

/** Owner-only endpoint examples that must remain absent from this policy. */
export const CRYPTO_USER_DENIED_EXAMPLES: readonly RemoteAccessAction[] = [
  'settings/describe',
  'settings/mutate',
  'pluginManager/listPlugins',
  'pluginInventory/list',
  'mcpManager/watch',
  'connectorAccounts/watch',
  'account/startSignIn',
  'credentials/describe',
  'credentials/set',
  'directoryPicker/pick',
]

/**
 * Build the deny-by-default policy for one authenticated Crypto user.
 * @param facts - synchronous owners read for each decision.
 * @returns the policy registered for the `crypto-user` principal kind.
 */
export function createCryptoUserPolicy(facts: CryptoUserAccessFacts): RemoteAccessPolicy<CryptoUserPrincipal> {
  return {
    bindings(principal) {
      const bindings: RemoteAccessBinding[] = [
        { role: CRYPTO_USER_GLOBAL_ROLE, resource: { kind: 'global' } },
      ]
      for (const id of facts.sessionIds(principal.userId)) {
        bindings.push({ role: CRYPTO_USER_SESSION_ROLE, resource: { kind: 'session', id } })
      }
      for (const id of facts.workspaceIds(principal.userId)) {
        bindings.push({ role: CRYPTO_USER_WORKSPACE_ROLE, resource: { kind: 'workspace', id } })
      }
      return bindings
    },
    explain(request) {
      if (request.resources.some(resource => resource.kind === 'session' || resource.kind === 'workspace')) {
        return 'not-owned'
      }
      return 'not-allowed'
    },
  }
}
