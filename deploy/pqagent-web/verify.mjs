#!/usr/bin/env node

import { execFile } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import http from 'node:http'
import { readFile } from 'node:fs/promises'
import { join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { promisify } from 'node:util'
import { EXPECTED_SKILL_NAMES } from './entrypoint.mjs'

const execFileAsync = promisify(execFile)
const DEFAULT_PUBLIC_URL = 'https://pqagent.cryptollm.net/'
const MAX_RESPONSE_BYTES = 4 * 1024 * 1024

function fail(message) {
  throw new Error(message)
}

function takeOption(args, index, name) {
  const value = args[index + 1]
  if (value === undefined || value.startsWith('--')) fail(`${name} requires a value`)
  return value
}

function parseArgs(args) {
  const options = {
    container: 'crypto-harness-web',
    port: 18080,
    publicUrl: DEFAULT_PUBLIC_URL,
    stateDir: resolve('var/state'),
    urlOnly: false,
  }
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index]
    const equals = arg.indexOf('=')
    let name = arg
    let inline
    if (equals >= 0) {
      name = arg.slice(0, equals)
      inline = arg.slice(equals + 1)
    }
    const value = () => {
      if (inline !== undefined) {
        if (inline === '') fail(`${name} requires a value`)
        return inline
      }
      const next = takeOption(args, index, name)
      index += 1
      return next
    }
    if (name === '--url-only') {
      if (inline !== undefined) fail('--url-only takes no value')
      options.urlOnly = true
    } else if (name === '--container') {
      options.container = value()
    } else if (name === '--port') {
      const port = Number(value())
      if (!Number.isSafeInteger(port) || port < 1 || port > 65535) fail('--port must be an integer from 1 to 65535')
      options.port = port
    } else if (name === '--public-url') {
      options.publicUrl = value()
    } else if (name === '--state-dir') {
      options.stateDir = resolve(value())
    } else {
      fail(`unknown option: ${arg}`)
    }
  }
  let publicUrl
  try {
    publicUrl = new URL(options.publicUrl)
  } catch {
    fail('--public-url must be a valid URL')
  }
  if (publicUrl.protocol !== 'https:' || publicUrl.username !== '' || publicUrl.password !== ''
    || publicUrl.search !== '' || publicUrl.hash !== '') {
    fail('--public-url must be a credential-free HTTPS root without query or fragment')
  }
  if (!publicUrl.pathname.endsWith('/')) publicUrl.pathname += '/'
  return { ...options, publicUrl }
}

async function containerLogs(container) {
  try {
    const result = await execFileAsync('docker', ['logs', container], {
      encoding: 'utf8',
      maxBuffer: 32 * 1024 * 1024,
    })
    return `${result.stdout}\n${result.stderr}`
  } catch (error) {
    const code = typeof error?.code === 'number' ? ` (exit ${error.code})` : ''
    fail(`docker logs ${container} failed${code}; check the container name and Docker access`)
  }
}

/**
 * Extract only the current container's launch-token URL for the configured public root.
 * @param logs - container standard output and standard error text.
 * @param publicUrl - expected public Web root.
 * @returns the newest valid tokenized login URL.
 */
export function extractLoginUrl(logs, publicUrl) {
  const expected = publicUrl instanceof URL ? publicUrl : new URL(publicUrl)
  const clean = logs.replace(/\u001b\[[0-?]*[ -/]*[@-~]/gu, '')
  const candidates = clean.match(/https:\/\/[^\s"'<>]+/gu) ?? []
  let selected
  for (let raw of candidates) {
    raw = raw.replace(/[),.;\]}]+$/u, '')
    let candidate
    try {
      candidate = new URL(raw)
    } catch {
      continue
    }
    const tokens = candidate.searchParams.getAll('token')
    const queryKeys = [...candidate.searchParams.keys()]
    if (candidate.host !== expected.host
      || candidate.pathname !== expected.pathname
      || candidate.username !== ''
      || candidate.password !== ''
      || candidate.hash !== ''
      || queryKeys.length !== 1
      || queryKeys[0] !== 'token'
      || tokens.length !== 1
      || !/^[A-Za-z0-9_-]{16,}$/u.test(tokens[0])) {
      continue
    }
    selected = candidate
  }
  if (selected === undefined) {
    fail(`no valid tokenized login URL for ${expected.origin}${expected.pathname} was found in container logs`)
  }
  return selected
}

function rawRequest(port, path, { method = 'GET', headers = {}, body } = {}) {
  return new Promise((resolveRequest, reject) => {
    const requestHeaders = { ...headers }
    if (body !== undefined) requestHeaders['content-length'] = Buffer.byteLength(body)
    const request = http.request({
      host: '127.0.0.1',
      port,
      path,
      method,
      headers: requestHeaders,
      agent: false,
    }, (response) => {
      const chunks = []
      let received = 0
      response.on('data', (chunk) => {
        received += chunk.byteLength
        if (received > MAX_RESPONSE_BYTES) {
          response.destroy(new Error('response body exceeded verification limit'))
          return
        }
        chunks.push(chunk)
      })
      response.once('error', reject)
      response.once('end', () => {
        resolveRequest({
          status: response.statusCode ?? 0,
          headers: response.headers,
          body: Buffer.concat(chunks).toString('utf8'),
        })
      })
    })
    request.setTimeout(30_000, () => request.destroy(new Error('request timed out')))
    request.once('error', reject)
    if (body !== undefined) request.write(body)
    request.end()
  })
}

function authority(url) {
  return url.host
}

function origin(url) {
  return url.origin
}

function redact(message, secrets) {
  let text = String(message)
  for (const secret of secrets) {
    if (secret !== '') text = text.replaceAll(secret, '[redacted]')
  }
  return text.replace(/([?&]token=)[^&\s]+/gu, '$1[redacted]')
}

function cookieFrom(response) {
  if (response.status !== 302 && response.status !== 303) {
    fail(`launch-token exchange returned HTTP ${response.status}; expected a 302 or 303 redirect`)
  }
  let setCookies = []
  if (Array.isArray(response.headers['set-cookie'])) setCookies = response.headers['set-cookie']
  else if (response.headers['set-cookie'] !== undefined) setCookies = [response.headers['set-cookie']]
  for (const header of setCookies) {
    const pair = header.split(';', 1)[0]
    const separator = pair.indexOf('=')
    if (separator <= 0 || separator === pair.length - 1) continue
    if (/;\s*(?:max-age=0|expires=thu,\s*01\s+jan\s+1970)/iu.test(header)) continue
    return pair
  }
  fail('launch-token exchange did not issue a browser session cookie')
}

async function rpc(port, publicUrl, cookie, method, args) {
  const rpcId = randomUUID()
  const body = JSON.stringify({
    type: 'client-request',
    rpcId,
    method,
    payload: { args },
  })
  let response
  try {
    response = await rawRequest(port, `/api/${method}`, {
      method: 'POST',
      headers: {
        host: authority(publicUrl),
        origin: origin(publicUrl),
        cookie,
        'content-type': 'application/json',
        accept: 'application/json',
      },
      body,
    })
  } catch (error) {
    fail(`${method} request failed: ${redact(error instanceof Error ? error.message : error, [cookie])}`)
  }
  if (response.status === 403) {
    fail(`${method} was refused with HTTP 403; check --trusted-host and the --public-url host`)
  }
  let envelope
  try {
    envelope = JSON.parse(response.body)
  } catch {
    fail(`${method} returned HTTP ${response.status} with a non-JSON response`)
  }
  const result = envelope?.result
  if (response.status !== 200 || result?.ok !== true) {
    const code = typeof result?.error?.code === 'string' ? result.error.code : `http-${response.status}`
    const message = typeof result?.error?.message === 'string' ? result.error.message : 'request failed'
    fail(`${method} failed (${code}): ${redact(message, [cookie])}`)
  }
  return result.value
}

function rowsById(patch, id) {
  const rows = patch.filter(row => row?.id === id)
  if (rows.length !== 1) fail(`generated patch must contain exactly one ${id} row, found ${rows.length}`)
  return rows[0]
}

async function checkPatch(stateDir) {
  const path = join(stateDir, 'generated', 'pqagent-web.patch.json')
  let patch
  try {
    patch = JSON.parse(await readFile(path, 'utf8'))
  } catch (error) {
    fail(`cannot read generated deployment patch at ${path}: ${error?.code ?? 'invalid JSON'}`)
  }
  if (!Array.isArray(patch)) fail('generated deployment patch must be a JSON array')
  const defaultModel = rowsById(patch, 'agent-default-model').config
  if (defaultModel?.provider !== 'pqagent-model' || typeof defaultModel?.model !== 'string' || defaultModel.model === '') {
    fail('generated patch does not select the pqagent-model default')
  }
  const provider = rowsById(patch, 'llm-pi-ai').config?.providers?.['pqagent-model']
  if (provider?.api !== 'openai-completions'
    || provider?.apiKeyEnv !== 'PQAGENT_API_KEY'
    || provider?.models?.length !== 1
    || provider.models[0]?.id !== defaultModel.model
    || provider.models[0]?.reasoningEfforts !== false
    || provider?.retryPolicy?.mode !== 'normal'
    || provider?.retryPolicy?.maxRetries !== 1) {
    fail('generated pqagent-model provider configuration is incomplete')
  }
  const tools = rowsById(patch, 'tool-cryptanalysis-local').config?.tools
  if (!Array.isArray(tools)) fail('generated patch has no local cryptanalysis tool list')
  const names = tools.map(tool => tool?.name).sort()
  if (JSON.stringify(names) !== JSON.stringify(['pqagent_doctor', 'pqagent_read_pdf'])) {
    fail(`generated patch has unexpected local tools: ${names.join(', ')}`)
  }
  for (const tool of tools) {
    if (tool.permissionMode !== 'workspace-write'
      || tool.workingDirectory !== '/workspace/results'
      || !Array.isArray(tool.envAllowlist)
      || tool.envAllowlist.length !== 0) {
      fail(`generated tool ${tool.name} has unexpected sandbox or workspace settings`)
    }
  }
  return defaultModel.model
}

async function verify(args) {
  const logs = await containerLogs(args.container)
  const loginUrl = extractLoginUrl(logs, args.publicUrl)
  if (args.urlOnly) {
    console.log(loginUrl.href)
    return
  }

  const secrets = [loginUrl.searchParams.get('token') ?? '', loginUrl.href]
  let login
  try {
    login = await rawRequest(args.port, `${loginUrl.pathname}${loginUrl.search}`, {
      headers: {
        host: authority(args.publicUrl),
        origin: origin(args.publicUrl),
        accept: 'text/html',
      },
    })
  } catch (error) {
    fail(`local login request failed: ${redact(error instanceof Error ? error.message : error, secrets)}`)
  }
  const cookie = cookieFrom(login)
  secrets.push(cookie)

  const created = await rpc(args.port, args.publicUrl, cookie, 'session/create', {
    _request: { cwd: '/workspace/results' },
  })
  if (typeof created?.sessionId !== 'string' || created.sessionId === '') {
    fail('session/create returned no sessionId')
  }
  if (created.agentPreset !== 'standard') {
    fail(`session/create selected ${JSON.stringify(created.agentPreset)} instead of the standard preset`)
  }

  const catalog = await rpc(args.port, args.publicUrl, cookie, 'skills/list', {
    _request: { sessionId: created.sessionId },
  })
  if (!Array.isArray(catalog?.skills)) fail('skills/list returned no skill array')
  const listed = new Set(catalog.skills.map(skill => skill?.name))
  const missing = EXPECTED_SKILL_NAMES.filter(name => !listed.has(name))
  if (missing.length > 0) fail(`skills/list is missing bundled skills: ${missing.join(', ')}`)

  const providers = await rpc(args.port, args.publicUrl, cookie, 'llm/listProviders', {})
  if (!Array.isArray(providers) || !providers.some(provider => provider?.id === 'pqagent-model')) {
    fail('llm/listProviders does not include pqagent-model')
  }
  const model = await checkPatch(args.stateDir)

  console.log('PQAgent Web verification: PASS')
  console.log('auth: launch-token exchange issued a browser session cookie')
  console.log('session: session/create succeeded with the standard preset')
  console.log(`skills: ${EXPECTED_SKILL_NAMES.length}/${EXPECTED_SKILL_NAMES.length} bundled PQAgent skills present (${catalog.skills.length} total)`)
  console.log(`model: pqagent-model/${model} registered with openai-completions, reasoningEfforts=false, retry=normal/1`)
  console.log('tools: pqagent_doctor=workspace-write, pqagent_read_pdf=workspace-write')
}

const invokedAsEntrypoint = process.argv[1] !== undefined
  && resolve(process.argv[1]) === fileURLToPath(import.meta.url)

if (invokedAsEntrypoint) {
  const args = parseArgs(process.argv.slice(2))
  verify(args).catch((error) => {
    console.error(`pqagent-web verify: ${error instanceof Error ? error.message : 'verification failed'}`)
    process.exitCode = 1
  })
}
