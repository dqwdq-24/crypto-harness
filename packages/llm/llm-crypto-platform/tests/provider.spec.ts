/** End-to-end mock sign-in -> stored credential -> model-provider request authorization. */
import { once } from 'node:events'
import { createServer, type IncomingHttpHeaders, type ServerResponse } from 'node:http'
import { afterEach, describe, expect, it, vi } from 'vitest'
import LlmRuntime, { createUserMessage, type GenerateOptions, type StreamChunk } from '@deepseek-ai/dsh-llm'
import { MockCryptoAuthAdapter, cryptoUserId } from '@deepseek-ai/dsh-crypto-auth'
import { brandString } from '@deepseek-ai/dsh-brand'
import type { SessionId } from '@deepseek-ai/dsh-session'
import { mountCryptoAuth, type MountedCryptoAuth } from '../../../auth/crypto-auth/tests/harness.ts'
import { TwoUserAdapter } from '../../../auth/crypto-auth/tests/two-user-adapter.ts'
import * as Provider from '../src/index.ts'

interface PlatformServer {
  readonly url: string
  readonly requests: Array<{ readonly path: string; readonly headers: IncomingHttpHeaders }>
  close(): Promise<void>
}

const sseEvents = [
  { type: 'message_start', message: { id: 'msg_1', model: 'mock-crypto-model', usage: { input_tokens: 2, output_tokens: 0 } } },
  { type: 'content_block_start', index: 0, content_block: { type: 'text', text: '' } },
  { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'authorized' } },
  { type: 'content_block_stop', index: 0 },
  { type: 'message_delta', delta: { stop_reason: 'end_turn' }, usage: { output_tokens: 1 } },
  { type: 'message_stop' },
]

function success(response: ServerResponse): void {
  response.writeHead(200, { 'content-type': 'text/event-stream' })
  for (const event of sseEvents) response.write(`data: ${JSON.stringify(event)}\n\n`)
  response.end()
}

async function platform(script: Array<(response: ServerResponse) => void>): Promise<PlatformServer> {
  const requests: PlatformServer['requests'] = []
  const server = createServer((request, response) => {
    requests.push({ path: request.url ?? '', headers: request.headers })
    const answer = script.shift()
    if (answer === undefined) response.writeHead(500).end('script exhausted')
    else answer(response)
  })
  server.listen(0, '127.0.0.1')
  await once(server, 'listening')
  const address = server.address()
  if (address === null || typeof address === 'string') throw new Error('platform fixture did not bind')
  return {
    url: `http://127.0.0.1:${address.port}`,
    requests,
    close: () => new Promise<void>((resolve) => {
      server.close(() => { resolve() })
      server.closeAllConnections()
    }),
  }
}

const subjects: MountedCryptoAuth[] = []
const servers: PlatformServer[] = []
afterEach(async () => {
  vi.restoreAllMocks()
  for (const subject of subjects.splice(0)) await subject.ctx.fiber.dispose()
  for (const server of servers.splice(0)) await server.close()
})

interface Chain {
  readonly auth: MountedCryptoAuth
  readonly owners: Map<SessionId, string>
  readonly sessionId: SessionId
}

async function chain(
  api: PlatformServer,
  config: Parameters<typeof mountCryptoAuth>[0] = {},
  options: Parameters<typeof mountCryptoAuth>[1] = {},
  sessionId = brandString<SessionId>('session-1'),
): Promise<Chain> {
  const auth = await mountCryptoAuth(Object.assign({
    mockPlatformBaseUrl: api.url,
    mockApiKey: 'model-chain-secret',
  }, config), options)
  subjects.push(auth)
  const owners = new Map<SessionId, string>()
  auth.ctx.provide('cryptoTenants', {
    sessionOwner: (id: SessionId) => owners.get(id),
  } as never)
  await auth.ctx.plugin(LlmRuntime).await()
  await auth.ctx.plugin(Provider, {
    provider: 'crypto-platform',
    displayName: 'Crypto Platform',
    models: [{ id: 'mock-crypto-model', name: 'Mock crypto model', inputModalities: ['text'] }],
  }).await()
  return { auth, owners, sessionId }
}

function options(sessionId?: SessionId): GenerateOptions {
  return {
    provider: 'crypto-platform',
    model: 'mock-crypto-model',
    messages: [createUserMessage({ source: { kind: 'user' }, content: [{ type: 'text', text: 'hello' }] })],
    ...(sessionId === undefined ? {} : { sessionId }),
  }
}

async function chunks(stream: AsyncIterable<StreamChunk>): Promise<StreamChunk[]> {
  const result: StreamChunk[] = []
  for await (const chunk of stream) result.push(chunk)
  return result
}

describe('llm-crypto-platform credential chain', () => {
  it('fails visibly before sign-in and never falls back to another provider credential', async () => {
    const api = await platform([])
    servers.push(api)
    const { auth, owners, sessionId } = await chain(api)
    owners.set(sessionId, cryptoUserId('mock-user'))
    const prepared = await auth.ctx.llm.prepareCall({ provider: 'crypto-platform', model: 'mock-crypto-model' })
    const output = await chunks(prepared.stream({ ...prepared.config, ...options(sessionId) }))
    expect(output.at(-1)).toMatchObject({
      type: 'finish',
      reason: { kind: 'error', failure: { code: 'ACCOUNT_SIGN_IN_REQUIRED' } },
    })
    expect(api.requests).toHaveLength(0)
  })

  it('uses the mock sign-in credential for the model request and maps a 401 to an explicit invalidated-credential error', async () => {
    const api = await platform([
      (response) => { response.writeHead(401, { 'content-type': 'application/json' }).end('{"error":{"message":"bad key"}}') },
      success,
    ])
    servers.push(api)
    const { auth, owners, sessionId } = await chain(api)
    await auth.signIn()
    owners.set(sessionId, cryptoUserId('mock-user'))
    const prepare = () => auth.ctx.llm.prepareCall({ provider: 'crypto-platform', model: 'mock-crypto-model' })
    const refresh = vi.spyOn(MockCryptoAuthAdapter.prototype, 'refreshCredential')

    const rejected = await prepare()
    const rejectedChunks = await chunks(rejected.stream({ ...rejected.config, ...options(sessionId) }))
    const failure = rejectedChunks.at(-1)
    expect(failure).toMatchObject({
      type: 'finish',
      reason: {
        kind: 'error',
        failure: {
          code: 'ACCOUNT_TOKEN_INVALID',
          message: 'The API management platform rejected the model credential. Crypto Harness invalidated it and will refresh on the next request.',
        },
      },
    })
    expect(JSON.stringify(failure)).not.toContain('model-chain-secret')
    await vi.waitFor(() => { expect(refresh).toHaveBeenCalled() })
    expect(api.requests[0]).toMatchObject({
      path: '/v1/messages',
      headers: { authorization: 'Bearer model-chain-secret' },
    })

    const accepted = await prepare()
    const output = await chunks(accepted.stream({ ...accepted.config, ...options(sessionId) }))
    expect(output.length).toBeGreaterThan(0)
    expect(api.requests).toHaveLength(2)
    expect(api.requests[1]?.headers.authorization).toBe('Bearer model-chain-secret')
  })

  it('reports exhausted platform quota before any model request is sent', async () => {
    const api = await platform([success])
    servers.push(api)
    const { auth, owners, sessionId } = await chain(api, { mockQuotaStatus: 'exhausted' })
    await auth.signIn()
    owners.set(sessionId, cryptoUserId('mock-user'))
    const prepared = await auth.ctx.llm.prepareCall({ provider: 'crypto-platform', model: 'mock-crypto-model' })
    const output = await chunks(prepared.stream({ ...prepared.config, ...options(sessionId) }))
    expect(output.at(-1)).toMatchObject({
      type: 'finish',
      reason: { kind: 'error', failure: { code: 'ACCOUNT_QUOTA' } },
    })
    expect(api.requests).toHaveLength(0)
  })

  it('uses each Session owner credential and base URL for concurrent model requests', async () => {
    const api = await platform([success, success])
    servers.push(api)
    const adapter = new TwoUserAdapter(subject => `${api.url}/${subject}`)
    const { auth, owners, sessionId: aliceSession } = await chain(api, {
      mode: 'external',
      issuer: 'https://identity.example',
      clientId: 'crypto-harness',
      redirectUri: 'http://localhost:3080/auth/crypto/callback',
      apiCredentialEndpoint: 'https://platform.example/credentials',
      adapterService: 'twoUserAuth',
    }, { adapter, adapterService: 'twoUserAuth' })
    await auth.signIn()
    await auth.signIn()
    const bobSession = brandString<SessionId>('session-2')
    owners.set(aliceSession, cryptoUserId('alice'))
    owners.set(bobSession, cryptoUserId('bob'))

    const aliceCall = await auth.ctx.llm.prepareCall({ provider: 'crypto-platform', model: 'mock-crypto-model' })
    const bobCall = await auth.ctx.llm.prepareCall({ provider: 'crypto-platform', model: 'mock-crypto-model' })
    const [aliceOutput, bobOutput] = await Promise.all([
      chunks(aliceCall.stream({ ...aliceCall.config, ...options(aliceSession) })),
      chunks(bobCall.stream({ ...bobCall.config, ...options(bobSession) })),
    ])
    expect(aliceOutput.length).toBeGreaterThan(0)
    expect(bobOutput.length).toBeGreaterThan(0)
    expect(api.requests.map(request => request.path).sort()).toEqual([
      '/alice/v1/messages',
      '/bob/v1/messages',
    ])
    const byPath = new Map(api.requests.map(request => [request.path, request.headers.authorization]))
    expect(byPath.get('/alice/v1/messages')).toBe('Bearer key-alice')
    expect(byPath.get('/bob/v1/messages')).toBe('Bearer key-bob')

    const unowned = await auth.ctx.llm.prepareCall({ provider: 'crypto-platform', model: 'mock-crypto-model' })
    const rejected = await chunks(unowned.stream({
      ...unowned.config,
      ...options(brandString<SessionId>('unowned-session')),
    }))
    expect(rejected.at(-1)).toMatchObject({
      type: 'finish',
      reason: { kind: 'error', failure: { code: 'ACCOUNT_SIGN_IN_REQUIRED' } },
    })
    expect(api.requests).toHaveLength(2)
  })
})
