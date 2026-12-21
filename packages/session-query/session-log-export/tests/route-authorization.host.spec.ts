import { describe, expect, it, vi } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import type { RemoteAccessDecision } from '@deepseek-ai/dsh-api-remote-access'
import type { PeerScope } from '@deepseek-ai/dsh-typert-protocol'
import { apply, SESSION_LOG_EXPORT_PATH } from '../src/index.ts'

interface RegisteredRoute {
  readonly path: string
  readonly authorize?: (request: Request, peer: PeerScope) => boolean
}

describe('session export exact-route authorization', () => {
  it('asks the session policy for every export route and denies a missing Session id', () => {
    const ctx = new Context()
    const routes: RegisteredRoute[] = []
    ctx.provide('commands', { register: () => () => {} } as never)
    ctx.provide('connection', {
      fetch: {
        register(route: RegisteredRoute) {
          routes.push(route)
          return async () => {}
        },
      },
    } as never)
    let decision: RemoteAccessDecision = { kind: 'allow' }
    const decide = vi.fn(() => decision)
    ctx.provide('remoteAccess', { decide } as never)
    apply(ctx, {})

    const route = routes.find(candidate => candidate.path === SESSION_LOG_EXPORT_PATH)
    if (route?.authorize === undefined) throw new Error('session export route has no authorization check')
    const principal = { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice' }
    const peer = { principal } as PeerScope
    expect(route.authorize(new Request('http://host/api/session.export?sessionId=session-owned'), peer)).toBe(true)
    expect(decide).toHaveBeenCalledWith({
      principal,
      action: 'session/export',
      resources: [{ kind: 'session', id: 'session-owned' }],
    })

    decision = { kind: 'deny', reason: 'not-owned' }
    expect(route.authorize(new Request('http://host/api/session.export?sessionId=session-owned'), peer)).toBe(false)
    expect(route.authorize(new Request('http://host/api/session.export'), peer)).toBe(false)
  })
})
