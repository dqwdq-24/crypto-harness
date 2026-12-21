#!/usr/bin/env node

import { execFileSync, spawn } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import {
  constants as fsConstants,
  existsSync,
} from 'node:fs'
import {
  access,
  chmod,
  lstat,
  mkdir,
  readdir,
  readFile,
  rename,
  rm,
  stat,
  symlink,
  writeFile,
} from 'node:fs/promises'
import { isIP } from 'node:net'
import { constants as osConstants } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

export const EXPECTED_SKILL_NAMES = Object.freeze([
  'attice-cryptography-security-skill',
  'code-based-cryptography-security-skill',
  'crypto-paper-formal-verifier',
  'hash-cryptography-security-skill',
  'hqc-security-assessment-skill',
  'isogeny-cryptography-security-skill',
  'lattice-cryptography-security-skill',
  'mpc-in-the-head-security-skill',
  'multivariate-cryptography-security-skill',
  'post-quantum-key-exchange-security-skill',
  'symmetric-cryptography-security-skill',
  'uov-security-assessment-skill',
])

const DEFAULT_PUBLIC_URL = 'https://pqagent.cryptollm.net/'
const DEFAULT_TRUSTED_HOSTS = Object.freeze([
  'pqagent.cryptollm.net',
  '8.137.78.198',
  '10.144.144.3',
  '192.168.3.19',
  '172.17.0.1',
  'localhost',
  '127.0.0.1',
])
const DISABLED_ROW_IDS = Object.freeze([
  'session-telemetry-otel',
  'session-log-deepseek',
  'session-title-llm',
  'llm-deepseek',
  'llm-deepseek-account',
  'deepseek-account',
  'plugin-package-inventory-deepseek',
  'web-search-deepseek',
  'web-fetch-http',
  'tool-web',
])
const SHIPPED_OVERLAY = 'packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml'
const SKILL_ASSETS = 'packages/cryptanalysis/skill-cryptanalysis/assets'
const CLI_ENTRYPOINT = 'apps/cli/lib/bin.js'
const WRITABLE_HOME = '/tmp/pqagent-home'
const ISABELLE_STATE = '/data2/nss-d/formal-tools/state/isabelle-home'
const MODEL_KEYS = new Set(['base_url', 'model', 'context_window', 'max_tokens', 'compat'])

/** Error for a deployment input that cannot produce a safe launch. */
class DeploymentError extends Error {
  constructor(message) {
    super(`pqagent-web: ${message}`)
    this.name = 'DeploymentError'
  }
}

function fail(message) {
  throw new DeploymentError(message)
}

function option(env, name, fallback) {
  const value = env[name]
  return value === undefined || value === '' ? fallback : value
}

function parsePort(value) {
  if (!/^[0-9]+$/u.test(value)) fail(`PQAGENT_SERVE_PORT must be an integer, got ${JSON.stringify(value)}`)
  const port = Number(value)
  if (!Number.isSafeInteger(port) || port < 1 || port > 65535) {
    fail(`PQAGENT_SERVE_PORT must be between 1 and 65535, got ${JSON.stringify(value)}`)
  }
  return port
}

function parsePublicUrl(value) {
  let url
  try {
    url = new URL(value)
  } catch {
    fail(`PQAGENT_PUBLIC_URL is not a valid URL: ${JSON.stringify(value)}`)
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    fail('PQAGENT_PUBLIC_URL must use http or https')
  }
  if (url.username !== '' || url.password !== '') {
    fail('PQAGENT_PUBLIC_URL must not contain credentials')
  }
  if (url.search !== '' || url.hash !== '') {
    fail('PQAGENT_PUBLIC_URL must not contain a query string or fragment')
  }
  if (!url.pathname.endsWith('/')) url.pathname += '/'
  return url.href
}

function parseTrustedHosts(value) {
  if (value === undefined || value.trim() === '') return [...DEFAULT_TRUSTED_HOSTS]
  const hosts = value.split(',').map(host => host.trim())
  if (hosts.some(host => host === '' || /[\s/\\]/u.test(host))) {
    fail('PQAGENT_TRUSTED_HOSTS must be a comma-separated list of host authorities without schemes or whitespace')
  }
  return [...new Set(hosts)]
}

function defaultRepo() {
  const local = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..')
  return existsSync(join(local, CLI_ENTRYPOINT)) ? local : '/repo'
}

/**
 * Resolve deployment configuration from environment variables without reading credentials.
 * @param env - environment-like object.
 * @returns normalized deployment paths and command-line settings.
 */
export function readOptions(env = process.env) {
  const repo = resolve(option(env, 'PQAGENT_REPO', defaultRepo()))
  return {
    modelConfigPath: resolve(option(env, 'PQAGENT_MODEL_CONFIG', '/config/model.json')),
    apiKeyFile: resolve(option(env, 'PQAGENT_API_KEY_FILE', '/config/api-key')),
    stateDir: resolve(option(env, 'PQAGENT_STATE_DIR', '/state')),
    workspace: resolve(option(env, 'PQAGENT_WORKSPACE', '/workspace/results')),
    repo,
    port: parsePort(option(env, 'PQAGENT_SERVE_PORT', '18080')),
    publicUrl: parsePublicUrl(option(env, 'PQAGENT_PUBLIC_URL', DEFAULT_PUBLIC_URL)),
    bindIp: option(env, 'PQAGENT_BIND_IP', ''),
    trustedHosts: parseTrustedHosts(env.PQAGENT_TRUSTED_HOSTS),
    skillsAssetDir: resolve(option(env, 'PQAGENT_SKILLS_ASSET_DIR', join(repo, SKILL_ASSETS))),
    promptFile: resolve(option(
      env,
      'PQAGENT_PROMPT_FILE',
      join(dirname(fileURLToPath(import.meta.url)), 'prompt.txt'),
    )),
    nodeBin: resolve(option(env, 'PQAGENT_NODE_BIN', '/node24')),
  }
}

async function requireFile(path, label, executable = false) {
  try {
    const info = await stat(path)
    if (!info.isFile()) fail(`${label} is not a regular file: ${path}`)
    await access(path, executable ? fsConstants.X_OK : fsConstants.R_OK)
  } catch (error) {
    if (error instanceof DeploymentError) throw error
    let reason = 'is not readable'
    if (error?.code === 'ENOENT') reason = 'does not exist'
    else if (executable) reason = 'is not executable'
    fail(`${label} ${reason}: ${path}`)
  }
}

async function readText(path, label) {
  await requireFile(path, label)
  try {
    return await readFile(path, 'utf8')
  } catch (error) {
    fail(`cannot read ${label} at ${path}: ${error?.code ?? 'unknown error'}`)
  }
}

/**
 * Validate the deployment model configuration document.
 * @param value - parsed JSON value from model.json.
 * @returns detached, validated model settings.
 */
export function validateModelConfig(value) {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    fail('model.json must contain one JSON object')
  }
  for (const key of Object.keys(value)) {
    if (!MODEL_KEYS.has(key)) fail(`model.json has unsupported field ${JSON.stringify(key)}`)
  }
  for (const key of MODEL_KEYS) {
    if (!Object.hasOwn(value, key)) fail(`model.json is missing required field ${JSON.stringify(key)}`)
  }

  if (typeof value.base_url !== 'string') fail('model.json base_url must be a string')
  if (value.base_url !== value.base_url.trim()) {
    fail('model.json base_url must not contain surrounding whitespace')
  }
  let base
  try {
    base = new URL(value.base_url)
  } catch {
    fail('model.json base_url must be an absolute http(s) URL')
  }
  if (base.protocol !== 'http:' && base.protocol !== 'https:') {
    fail('model.json base_url must use http or https')
  }
  if (base.username !== '' || base.password !== '') {
    fail('model.json base_url must not contain credentials')
  }
  if (base.search !== '' || base.hash !== '') {
    fail('model.json base_url must not contain a query string or fragment')
  }
  if (/\/chat\/completions\/?$/iu.test(base.pathname)) {
    fail('model.json base_url must be the API root, not a /chat/completions endpoint')
  }

  if (typeof value.model !== 'string' || value.model.trim() === '') {
    fail('model.json model must be a non-empty string')
  }
  if (value.model !== value.model.trim() || /[\u0000-\u001f\u007f]/u.test(value.model)) {
    fail('model.json model must not contain surrounding whitespace or control characters')
  }
  if (!Number.isSafeInteger(value.context_window) || value.context_window <= 0) {
    fail('model.json context_window must be a positive integer')
  }
  if (!Number.isSafeInteger(value.max_tokens) || value.max_tokens <= 0) {
    fail('model.json max_tokens must be a positive integer')
  }
  if (value.max_tokens >= value.context_window) {
    fail('model.json max_tokens must be smaller than context_window')
  }
  if (value.compat === null || typeof value.compat !== 'object' || Array.isArray(value.compat)) {
    fail('model.json compat must be a JSON object')
  }

  return {
    base_url: value.base_url,
    model: value.model,
    context_window: value.context_window,
    max_tokens: value.max_tokens,
    compat: structuredClone(value.compat),
  }
}

async function readModelConfig(path) {
  const text = await readText(path, 'model config')
  let parsed
  try {
    parsed = JSON.parse(text)
  } catch {
    fail(`model config is not valid JSON: ${path}`)
  }
  return validateModelConfig(parsed)
}

async function readApiKey(path) {
  let text
  try {
    text = await readFile(path, 'utf8')
  } catch (error) {
    if (error?.code === 'ENOENT') return { value: 'local-no-key', source: 'missing' }
    fail(`cannot read API key file ${path}: ${error?.code ?? 'unknown error'}`)
  }
  const value = text.trim()
  if (value === '') return { value: 'local-no-key', source: 'empty' }
  if (/[\u0000-\u001f\u007f]/u.test(value)) {
    fail(`API key file ${path} contains control characters`)
  }
  return { value, source: 'file' }
}

/**
 * Require the packaged bundle to expose the complete, known twelve-skill catalog.
 * @param assetDir - directory whose direct children are skill directories.
 * @returns the validated skill directory names.
 */
export async function validateSkillAssets(assetDir) {
  let entries
  try {
    entries = await readdir(assetDir, { withFileTypes: true })
  } catch (error) {
    fail(`skill assets directory is unavailable at ${assetDir}: ${error?.code ?? 'unknown error'}`)
  }
  const directories = []
  for (const entry of entries) {
    if (entry.isDirectory()) {
      directories.push(entry.name)
    } else if (entry.isSymbolicLink()) {
      try {
        if ((await stat(join(assetDir, entry.name))).isDirectory()) directories.push(entry.name)
      } catch (error) {
        fail(`skill asset entry ${join(assetDir, entry.name)} cannot be inspected: ${error?.code ?? 'unknown error'}`)
      }
    }
  }
  directories.sort()
  if (directories.length !== EXPECTED_SKILL_NAMES.length) {
    fail(`skill assets at ${assetDir} must contain exactly ${EXPECTED_SKILL_NAMES.length} skill directories, found ${directories.length}`)
  }
  for (const name of directories) {
    await requireFile(join(assetDir, name, 'SKILL.md'), `skill ${name} SKILL.md`)
  }
  return directories
}

function cryptanalysisTools(workspace) {
  return [
    {
      name: 'pqagent_doctor',
      description: 'Check whether the cryptographic analysis toolchain and assessment skills are available and report missing or broken components.',
      executable: 'pqagent',
      baseArgs: ['doctor'],
      parameters: [],
      timeoutMs: 120000,
      terminationGraceMs: 1000,
      maxOutputBytes: 262144,
      workingDirectory: workspace,
      permissionMode: 'workspace-write',
      envAllowlist: [],
    },
    {
      name: 'pqagent_read_pdf',
      description: 'Extract text from a PDF for cryptographic analysis, using OCR on pages that need it, and write the extracted text and a page-by-page record.',
      executable: 'pqagent-read-pdf',
      baseArgs: [],
      parameters: [
        {
          name: 'pdf',
          description: 'Path to the PDF file to extract.',
          type: 'string',
          required: true,
          binding: { kind: 'positional' },
        },
        {
          name: 'output',
          description: 'Path for a new output directory. It must not already exist.',
          type: 'string',
          required: true,
          binding: { kind: 'positional' },
        },
        {
          name: 'ocr',
          description: 'OCR mode: auto extracts embedded text first and uses OCR only on pages with little text; always uses OCR on every page; never disables OCR.',
          type: 'string',
          binding: { kind: 'option', flag: '--ocr' },
        },
        {
          name: 'language',
          description: 'OCR language or language set to use, such as eng or eng+chi_sim.',
          type: 'string',
          binding: { kind: 'option', flag: '--language' },
        },
        {
          name: 'maxPages',
          description: 'Maximum number of pages to process; defaults to 500.',
          type: 'integer',
          binding: { kind: 'option', flag: '--max-pages' },
        },
      ],
      timeoutMs: 300000,
      terminationGraceMs: 1000,
      maxOutputBytes: 65536,
      workingDirectory: workspace,
      permissionMode: 'workspace-write',
      envAllowlist: [],
    },
  ]
}

/**
 * Build the credential-free overlay patch applied after the shipped cryptanalysis bundle.
 * @param settings - validated model, prompt, directory, and tool settings.
 * @returns Cordis patch rows serialized as JSON/YAML.
 */
export function buildOverlayPatch({ model, prompt, workspace, skillsAssetDir }) {
  return [
    ...DISABLED_ROW_IDS.map(id => ({ id, disabled: true })),
    {
      id: 'agent-default-model',
      config: {
        provider: 'pqagent-model',
        model: model.model,
      },
    },
    {
      id: 'llm-pi-ai',
      config: {
        providers: {
          'pqagent-model': {
            api: 'openai-completions',
            apiKeyEnv: 'PQAGENT_API_KEY',
            baseURL: model.base_url,
            models: [{
              id: model.model,
              contextWindow: model.context_window,
              maxTokens: model.max_tokens,
              reasoningEfforts: false,
            }],
            compat: structuredClone(model.compat),
            retryPolicy: {
              mode: 'normal',
              maxRetries: 1,
            },
          },
        },
      },
    },
    {
      id: 'skill-cryptanalysis',
      config: {
        assetRoot: skillsAssetDir,
      },
    },
    {
      id: 'system-prompt',
      config: {
        includeHarnessIdentity: false,
        personaPrefix: prompt,
      },
    },
    {
      id: 'workspace-controller',
      config: {
        documentsDirectory: workspace,
      },
    },
    {
      id: 'agent-preset-registry',
      config: {
        default: 'standard',
        selectedDefault: 'standard',
      },
    },
    {
      id: 'tool-cryptanalysis-local',
      disabled: false,
      config: {
        tools: cryptanalysisTools(workspace),
      },
    },
  ]
}

async function writeOverlay(path, patch) {
  const directory = dirname(path)
  await mkdir(directory, { recursive: true, mode: 0o700 })
  const temporary = join(directory, `.pqagent-web-${randomBytes(12).toString('hex')}.tmp`)
  let committed = false
  try {
    await writeFile(temporary, `${JSON.stringify(patch, null, 2)}\n`, {
      encoding: 'utf8',
      mode: 0o600,
      flag: 'wx',
    })
    await rename(temporary, path)
    committed = true
  } finally {
    if (!committed) await rm(temporary, { force: true })
  }
}

async function prepareWritableHome(home) {
  const xdg = {
    XDG_CONFIG_HOME: join(home, 'config'),
    XDG_CACHE_HOME: join(home, 'cache'),
    XDG_DATA_HOME: join(home, 'data'),
    XDG_STATE_HOME: join(home, 'state'),
    XDG_RUNTIME_DIR: join(home, 'run'),
  }
  await mkdir(home, { recursive: true, mode: 0o700 })
  await chmod(home, 0o700)
  for (const directory of Object.values(xdg)) {
    await mkdir(directory, { recursive: true, mode: 0o700 })
    await chmod(directory, 0o700)
  }

  const link = join(home, '.isabelle')
  if (!existsSync(link)) {
    try {
      if ((await stat(ISABELLE_STATE)).isDirectory()) await symlink(ISABELLE_STATE, link, 'dir')
    } catch (error) {
      if (error?.code !== 'ENOENT' && error?.code !== 'ENOTDIR' && error?.code !== 'EEXIST') {
        console.warn(`[pqagent-web] optional Isabelle state link was not created (${error?.code ?? 'unknown error'})`)
      }
    }
  }
  return xdg
}

async function prepareStateDirs(stateDir, workspace) {
  await mkdir(stateDir, { recursive: true })
  const dshHome = join(stateDir, 'dsh')
  await mkdir(join(dshHome, 'profiles'), { recursive: true })
  await mkdir(join(dshHome, 'sessions'), { recursive: true })
  await mkdir(join(stateDir, 'generated'), { recursive: true, mode: 0o700 })
  await chmod(join(stateDir, 'generated'), 0o700)
  await mkdir(workspace, { recursive: true })
  return dshHome
}

function resolveBindIp(requested) {
  if (requested !== '') {
    if (isIP(requested) === 0) fail(`PQAGENT_BIND_IP must be one concrete IPv4 or IPv6 address, got ${JSON.stringify(requested)}`)
    if (requested === '0.0.0.0' || requested === '::') fail('PQAGENT_BIND_IP must not be a wildcard address')
    return requested
  }
  let output
  try {
    output = execFileSync('hostname', ['-i'], { encoding: 'utf8' })
  } catch {
    fail('cannot determine the container address with hostname -i; set PQAGENT_BIND_IP to one concrete interface address')
  }
  const address = output.trim().split(/\s+/u).find(candidate => isIP(candidate) !== 0 && candidate !== '0.0.0.0' && candidate !== '::')
  if (address === undefined) {
    fail('hostname -i returned no concrete interface address; set PQAGENT_BIND_IP to one concrete interface address')
  }
  return address
}

/**
 * Validate all deployment inputs and write the generated overlay and runtime directories.
 * @param options - normalized deployment options.
 * @param runtime - optional environment object that receives the API key without logging it.
 * @returns non-secret preparation facts used to launch the Web process.
 */
export async function prepareDeployment(options, runtime = {}) {
  const model = await readModelConfig(options.modelConfigPath)
  const prompt = (await readText(options.promptFile, 'prompt')).trim()
  if (prompt === '') fail(`prompt file is empty: ${options.promptFile}`)
  const cliEntrypoint = join(options.repo, CLI_ENTRYPOINT)
  const shippedOverlay = join(options.repo, SHIPPED_OVERLAY)
  await requireFile(cliEntrypoint, 'built CLI entrypoint')
  await requireFile(shippedOverlay, 'shipped PQAgent overlay')
  await requireFile(options.nodeBin, 'Node runtime', true)
  const skills = await validateSkillAssets(options.skillsAssetDir)
  const apiKey = await readApiKey(options.apiKeyFile)

  const xdg = await prepareWritableHome(WRITABLE_HOME)
  const dshHome = await prepareStateDirs(options.stateDir, options.workspace)
  const generatedPatch = join(options.stateDir, 'generated', 'pqagent-web.patch.json')
  const patch = buildOverlayPatch({
    model,
    prompt,
    workspace: options.workspace,
    skillsAssetDir: options.skillsAssetDir,
  })
  await writeOverlay(generatedPatch, patch)

  if (runtime.env !== undefined) {
    Object.assign(runtime.env, {
      HOME: WRITABLE_HOME,
      TMPDIR: '/tmp',
      ...xdg,
      DSH_HOME: dshHome,
      CRYPTO_HOME: dshHome,
      PQAGENT_API_KEY: apiKey.value,
      PQAGENT_REPO: options.repo,
      PQAGENT_WORKSPACE: options.workspace,
      PQAGENT_STATE_DIR: options.stateDir,
    })
  }

  return {
    model,
    promptLength: prompt.length,
    skills,
    apiKeySource: apiKey.source,
    cliEntrypoint,
    shippedOverlay,
    generatedPatch,
    xdg,
    dshHome,
    bindIp: resolveBindIp(options.bindIp),
  }
}

function launch(options, prepared, env) {
  const args = [
    prepared.cliEntrypoint,
    '--profile', 'web',
    '--patch', prepared.shippedOverlay,
    '--patch', prepared.generatedPatch,
    '--no-open',
    '--host', prepared.bindIp,
    '--port', String(options.port),
    ...options.trustedHosts.flatMap(host => ['--trusted-host', host]),
    '--public-url', options.publicUrl,
  ]

  let apiKeyStatus = `absent (${prepared.apiKeySource})`
  if (prepared.apiKeySource === 'file') apiKeyStatus = 'configured'
  console.log([
    '[pqagent-web]',
    `repo=${options.repo}`,
    `workspace=${options.workspace}`,
    `state=${options.stateDir}`,
    `model=pqagent-model/${prepared.model.model}`,
    `api-key=${apiKeyStatus}`,
    `skills=${prepared.skills.length}`,
    `listen=${prepared.bindIp}:${options.port}`,
    `public-url=${options.publicUrl}`,
  ].join(' '))

  const child = spawn(options.nodeBin, args, {
    cwd: options.workspace,
    env,
    stdio: 'inherit',
  })
  let finished = false
  const forwardedSignals = ['SIGINT', 'SIGTERM', 'SIGHUP']
  const listeners = new Map()
  for (const signal of forwardedSignals) {
    const listener = () => {
      if (finished) return
      try {
        child.kill(signal)
      } catch {
        // The child already exited; its exit handler owns the final status.
      }
    }
    listeners.set(signal, listener)
    process.on(signal, listener)
  }
  const removeListeners = () => {
    for (const [signal, listener] of listeners) process.off(signal, listener)
  }
  child.once('error', (error) => {
    if (finished) return
    finished = true
    removeListeners()
    console.error(`pqagent-web: failed to launch ${options.nodeBin}: ${error.code ?? 'unknown error'}`)
    process.exitCode = 1
  })
  child.once('exit', (code, signal) => {
    if (finished) return
    finished = true
    removeListeners()
    if (signal !== null) {
      const number = osConstants.signals[signal]
      process.exitCode = number === undefined ? 1 : 128 + number
    } else {
      process.exitCode = code ?? 1
    }
  })
}

async function main() {
  const options = readOptions(process.env)
  const prepared = await prepareDeployment(options, { env: process.env })
  launch(options, prepared, process.env)
}

const invokedAsEntrypoint = process.argv[1] !== undefined
  && fileURLToPath(import.meta.url) === resolve(process.argv[1])

if (invokedAsEntrypoint) {
  main().catch((error) => {
    console.error(error instanceof Error ? error.message : 'pqagent-web: startup failed')
    process.exitCode = 1
  })
}
