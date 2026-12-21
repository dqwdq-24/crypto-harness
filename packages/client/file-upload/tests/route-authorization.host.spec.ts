import { describe, expect, it, vi } from 'vitest'
import { Context } from '@deepseek-ai/cordis'
import type { ConnectionFetchRoute } from '@deepseek-ai/dsh-client-connection'
import type { RemoteAccessDecision } from '@deepseek-ai/dsh-api-remote-access'
import FileUploads from '../src/index.ts'

describe('file upload exact-route authorization', () => {
  it('delegates a crypto-user request to the Session policy and fails closed without a decision', () => {
    const ctx = new Context()
    const routes: ConnectionFetchRoute[] = []
    ctx.provide('agents', {} as never)
    ctx.provide('attachments', {} as never)
    ctx.provide('commands', { registerFileReceiptResolver: () => () => {} } as never)
    ctx.provide('connection', {
      fetch: {
        register(route: ConnectionFetchRoute) {
          routes.push(route)
          return async () => {}
        },
      },
    } as never)
    let decision: RemoteAccessDecision = { kind: 'allow' }
    const decide = vi.fn(() => decision)
    ctx.provide('remoteAccess', { decide } as never)
    new FileUploads(ctx)

    const route = routes[0]
    if (route?.authorize === undefined) throw new Error('file upload route has no authorization check')
    const request = new Request(
      'http://host/api/session/uploadFileBinary?sessionId=session-owned',
      { method: 'POST' },
    )
    const peer = {
      principal: { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice' },
    } as never
    expect(route.authorize(request, peer)).toBe(true)
    expect(decide).toHaveBeenCalledWith({
      principal: { kind: 'crypto-user', userId: 'a'.repeat(64), subject: 'alice' },
      action: 'fileUploads/upload',
      resources: [{ kind: 'session', id: 'session-owned' }],
    })

    decision = { kind: 'deny', reason: 'not-owned' }
    expect(route.authorize(request, peer)).toBe(false)
    expect(route.authorize(new Request('http://host/api/session/uploadFileBinary', { method: 'POST' }), peer)).toBe(false)
  })
})
