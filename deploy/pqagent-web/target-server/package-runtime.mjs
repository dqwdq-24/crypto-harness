#!/usr/bin/env node

/**
 * Build the pruned Crypto Harness runtime installed at /opt/crypto-harness.
 *
 * Workspace packages contribute only built/runtime files. Their node_modules
 * entries are kept as links, while each link target is copied at the same
 * repository-relative path. This preserves pnpm's resolution layout without
 * copying unrelated workspace packages and build-only dependencies.
 * @module deploy/pqagent-web/target-server/package-runtime
 */

import { spawnSync } from 'node:child_process'
import {
  constants as fsConstants,
  existsSync,
} from 'node:fs'
import {
  access,
  chmod,
  copyFile,
  lstat,
  mkdir,
  mkdtemp,
  readFile,
  readdir,
  readlink,
  realpath,
  rename,
  rm,
  rmdir,
  stat,
  symlink,
} from 'node:fs/promises'
import { tmpdir } from 'node:os'
import {
  basename,
  dirname,
  join,
  relative,
  resolve,
  sep,
} from 'node:path'
import { fileURLToPath } from 'node:url'

const SCRIPT_DIR = dirname(fileURLToPath(import.meta.url))
const REPO_DEFAULT = resolve(SCRIPT_DIR, '..', '..', '..')
const NODE_DEFAULT = '/tmp/crypto-harness-toolchain.DmwrtA/bin/node'
const LANDLOCK_RELATIVE = 'native/system/packages/linux-x64/bin/landlock-run'
const CLI_RELATIVE = 'apps/cli/lib/bin.js'
const PATCH_RELATIVE = 'packages/cryptanalysis/bundle-cryptanalysis/pqagent.patch.yml'
const SKILLS_RELATIVE = 'packages/cryptanalysis/skill-cryptanalysis/assets'
const EXPECTED_SKILLS = Object.freeze([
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

const EXCLUDED_DIRECTORY_NAMES = new Set([
  '.git',
  '.github',
  '.codex-runs',
  '.changeset',
  '.vscode',
  '__tests__',
  'benchmarks',
  'coverage',
  'docs',
  'example',
  'examples',
  'snapshots',
  'spec',
  'specs',
  'src',
  'stress-tests',
  'test',
  'tests',
  'types',
  'website',
])

const EXCLUDED_FILE_PATTERNS = [
  /(?:^|[._-])(?:test|spec|e2e)(?:[._-]|$)/iu,
  /\.(?:ts|tsx|mts|cts|map|tsbuildinfo)$/iu,
  /^(?:changelog|codeowners|contributing|license|notice|readme)(?:\.|$)/iu,
  /^(?:package-lock\.json|pnpm-lock\.yaml|tsconfig(?:\..*)?\.json)$/iu,
]

const RUNTIME_ASSET_DIRECTORY_NAMES = new Set([
  'assets',
  'dist',
  'locale',
  'locales',
  'presets',
])

const TEST_OR_SPEC_DIRECTORY_NAMES = new Set([
  '__tests__',
  'spec',
  'specs',
  'test',
  'tests',
])

const TEST_OR_SPEC_FILE_PATTERN = /(?:^|[._-])(?:test|spec|e2e)(?:[._-]|$)/iu

const SEED_PACKAGES = Object.freeze([
  'apps/cli',
  'apps/web',
  'packages/bundle/web-app',
  'packages/cryptanalysis/bundle-cryptanalysis',
  'packages/cryptanalysis/skill-cryptanalysis',
])

const EXTERNAL_EXCLUDED_DIRECTORY_NAMES = new Set([
  '__tests__',
  'coverage',
  'docs',
  'spec',
  'specs',
  'test',
  'tests',
])

const EXTERNAL_EXCLUDED_FILE_PATTERNS = [
  /\.(?:d\.ts|map)$/iu,
  /^(?:changelog|license|notice|readme)(?:\.|$)/iu,
]

function fail(message) {
  throw new Error(`package-runtime: ${message}`)
}

function inside(root, candidate) {
  const rel = relative(root, candidate)
  return rel !== '' && !rel.startsWith(`..${sep}`) && rel !== '..' && !rel.startsWith(sep)
}

function sameOrInside(root, candidate) {
  return candidate === root || inside(root, candidate)
}

/**
 * Return whether a repository-relative package path is excluded from a
 * workspace package copy.
 * @param relativePath - slash-independent path below a workspace package.
 * @param isDirectory - whether the entry is a directory.
 * @returns true when the entry is test, documentation, source, or build metadata.
 */
export function isExcludedRuntimePath(relativePath, isDirectory) {
  const parts = relativePath.split(/[\\/]/u).filter(Boolean)
  const name = parts.at(-1) ?? ''
  const assetIndex = parts.findIndex(part => RUNTIME_ASSET_DIRECTORY_NAMES.has(part))
  if (assetIndex >= 0) {
    const assetParts = parts.slice(assetIndex + 1)
    if (assetParts.some(part => TEST_OR_SPEC_DIRECTORY_NAMES.has(part))) return true
    if (isDirectory) return false
    return TEST_OR_SPEC_FILE_PATTERN.test(name) || /\.(?:map|tsbuildinfo)$/iu.test(name)
  }
  if (parts.some(part => EXCLUDED_DIRECTORY_NAMES.has(part))) return true
  if (isDirectory) return false
  return EXCLUDED_FILE_PATTERNS.some(pattern => pattern.test(name))
}

function isExcludedExternalPath(relativePath, isDirectory) {
  const parts = relativePath.split('/').filter(Boolean)
  const name = parts.at(-1) ?? ''
  const assetIndex = parts.findIndex(part => RUNTIME_ASSET_DIRECTORY_NAMES.has(part))
  if (assetIndex >= 0) {
    const assetParts = parts.slice(assetIndex + 1)
    if (assetParts.some(part => TEST_OR_SPEC_DIRECTORY_NAMES.has(part))) return true
    if (isDirectory) return false
    return TEST_OR_SPEC_FILE_PATTERN.test(name) || /\.(?:map|tsbuildinfo)$/iu.test(name)
  }
  if (parts.some(part => EXTERNAL_EXCLUDED_DIRECTORY_NAMES.has(part))) return true
  if (isDirectory) return false
  if (TEST_OR_SPEC_FILE_PATTERN.test(name)) return true
  return EXTERNAL_EXCLUDED_FILE_PATTERNS.some(pattern => pattern.test(name))
}

const NON_RUNTIME_PACKAGE_TOP_LEVEL_DIRS = new Set(['reference', 'scripts'])

function usage() {
  return `Usage: package-runtime.mjs --output DIR [options]

Create a pruned Crypto Harness runtime tree for /opt/crypto-harness.
The output must not be inside the source repository and must be absent or empty.

Options:
  --repo PATH             source repository (default: ${REPO_DEFAULT})
  --output PATH           destination runtime directory (required)
  --node-bin PATH         Node 24 executable (default: ${NODE_DEFAULT})
  --landlock-bin PATH     landlock-run source (default: <repo>/${LANDLOCK_RELATIVE})
  --skip-validation       skip the staged CLI/config check (fixture tests only)
  -h, --help              show this help

Validation invokes the staged Node executable for --help and composes the Web
profile with the cryptanalysis overlay through --dump-config. It does not open
a listening socket, inspect credentials, or read model configuration.
`
}

function value(args, index, name) {
  const item = args[index + 1]
  if (item === undefined || item.startsWith('--')) fail(`${name} requires a value`)
  return item
}

function parseArgs(args) {
  const options = {
    repo: REPO_DEFAULT,
    output: '',
    nodeBin: NODE_DEFAULT,
    landlockBin: '',
    validate: true,
    help: false,
  }
  for (let index = 0; index < args.length; index += 1) {
    const arg = args[index]
    if (arg === '--repo') {
      options.repo = value(args, index, arg)
      index += 1
    } else if (arg === '--output') {
      options.output = value(args, index, arg)
      index += 1
    } else if (arg === '--node-bin') {
      options.nodeBin = value(args, index, arg)
      index += 1
    } else if (arg === '--landlock-bin') {
      options.landlockBin = value(args, index, arg)
      index += 1
    } else if (arg === '--skip-validation') {
      options.validate = false
    } else if (arg === '--help' || arg === '-h') {
      options.help = true
    } else {
      fail(`unknown option '${arg}'; run --help`)
    }
  }
  return options
}

async function fileMode(path) {
  return (await lstat(path)).mode & 0o777
}

async function copyRegular(source, destination, mode) {
  await mkdir(dirname(destination), { recursive: true })
  try {
    await copyFile(source, destination, fsConstants.COPYFILE_FICLONE)
  } catch (error) {
    if (error?.code !== 'EINVAL' && error?.code !== 'ENOTSUP' && error?.code !== 'EXDEV') throw error
    await copyFile(source, destination, fsConstants.COPYFILE_EXCL)
  }
  await chmod(destination, mode)
}

async function checkExecutable(path, label) {
  await access(path, fsConstants.R_OK | fsConstants.X_OK).catch(() => {
    fail(`${label} is missing or not executable: ${path}`)
  })
}

async function runtimeSize(root) {
  let total = 0
  async function walk(directory) {
    for (const entry of await readdir(directory, { withFileTypes: true })) {
      const path = join(directory, entry.name)
      if (entry.isDirectory()) {
        await walk(path)
      } else {
        total += (await lstat(path)).size
      }
    }
  }
  await walk(root)
  return total
}

async function stageRuntime(options) {
  const sourceRepo = await realpath(options.repo).catch(() => fail(`repository does not exist: ${options.repo}`))
  if (!(await stat(sourceRepo)).isDirectory()) fail(`repository is not a directory: ${sourceRepo}`)
  await checkExecutable(join(sourceRepo, CLI_RELATIVE), 'built CLI entrypoint')
  await checkExecutable(options.nodeBin, 'Node 24 executable')
  const nodeVersion = spawnSync(options.nodeBin, ['--version'], { encoding: 'utf8' })
  if (nodeVersion.status !== 0 || !/^v24\./u.test(nodeVersion.stdout.trim())) {
    fail(`--node-bin must execute Node 24, found ${JSON.stringify(nodeVersion.stdout.trim() || nodeVersion.stderr.trim())}`)
  }
  const landlockSource = resolve(
    options.landlockBin === '' ? join(sourceRepo, LANDLOCK_RELATIVE) : options.landlockBin,
  )
  await checkExecutable(landlockSource, 'landlock-run')
  const canonicalLandlock = await realpath(landlockSource)

  const requestedOutput = resolve(options.output)
  if (requestedOutput === sourceRepo || sameOrInside(sourceRepo, requestedOutput)) {
    fail(`output must be outside the source repository: ${requestedOutput}`)
  }
  if (existsSync(requestedOutput)) {
    const info = await lstat(requestedOutput)
    if (!info.isDirectory() || info.isSymbolicLink()) fail(`output is not a directory: ${requestedOutput}`)
    if ((await readdir(requestedOutput)).length !== 0) fail(`output directory is not empty: ${requestedOutput}`)
  }
  await mkdir(dirname(requestedOutput), { recursive: true })
  const staging = await mkdtemp(join(dirname(requestedOutput), `.${basename(requestedOutput)}.stage.`))
  let committed = false

  try {
    const copiedRoots = new Set()
    const queuedRoots = []
    const queuedFiles = new Set()
    const enqueuePath = async (path) => {
      const canonical = await realpath(path).catch(() => undefined)
      if (canonical === undefined) return
      if (!sameOrInside(sourceRepo, canonical)) {
        fail(`runtime link resolves outside the source repository: ${path}`)
      }
      const info = await stat(canonical)
      if (info.isDirectory()) {
        if (!copiedRoots.has(canonical) && !queuedRoots.includes(canonical)) queuedRoots.push(canonical)
      } else if (info.isFile()) {
        queuedFiles.add(canonical)
      }
    }

    const copyLink = async (source, destination) => {
      const target = await readlink(source)
      await mkdir(dirname(destination), { recursive: true })
      await symlink(target, destination)
      const resolved = resolve(dirname(source), target)
      if (resolved === sourceRepo || inside(sourceRepo, resolved)) await enqueuePath(resolved)
    }

    const readRuntimeDependencyNames = async (packageRoot) => {
      const manifestPath = join(packageRoot, 'package.json')
      if (!existsSync(manifestPath)) return []
      let manifest
      try {
        manifest = JSON.parse(await readFile(manifestPath, 'utf8'))
      } catch {
        fail(`cannot parse package manifest: ${manifestPath}`)
      }
      const names = new Set()
      for (const field of ['dependencies', 'optionalDependencies', 'peerDependencies']) {
        const rows = manifest?.[field]
        if (rows === undefined) continue
        if (rows === null || typeof rows !== 'object' || Array.isArray(rows)) {
          fail(`${field} must be an object in ${manifestPath}`)
        }
        for (const name of Object.keys(rows)) names.add(name)
      }
      return [...names].sort()
    }

    const copyNodeModulesLayout = async (source, destination, allowedNames = null, scope = '') => {
      await mkdir(destination, { recursive: true })
      for (const entry of await readdir(source, { withFileTypes: true })) {
        const from = join(source, entry.name)
        const to = join(destination, entry.name)
        const packageName = scope === '' ? entry.name : `${scope}/${entry.name}`
        if (allowedNames !== null && entry.name !== '.bin') {
          if (scope === '' && entry.name.startsWith('@') && entry.isDirectory()) {
            const hasAllowedChild = allowedNames.some(name => name.startsWith(`${entry.name}/`))
            if (hasAllowedChild) await copyNodeModulesLayout(from, to, allowedNames, entry.name)
            continue
          }
          if (!allowedNames.includes(packageName)) continue
        }
        if (entry.isSymbolicLink()) {
          await copyLink(from, to)
        } else if (entry.isDirectory()) {
          await copyNodeModulesLayout(from, to, allowedNames, '')
        } else if (entry.isFile()) {
          await copyRegular(from, to, await fileMode(from))
        }
      }
    }

    const copyWorkspaceNodeModules = async (source, destination, packageRoot) => {
      const allowedNames = await readRuntimeDependencyNames(packageRoot)
      if (allowedNames.length === 0) return
      await mkdir(destination, { recursive: true })
      const allowedRoots = []
      for (const name of allowedNames) {
        const link = join(source, name)
        if (!existsSync(link)) continue
        const destinationLink = join(destination, name)
        await mkdir(dirname(destinationLink), { recursive: true })
        const info = await lstat(link)
        if (info.isSymbolicLink()) {
          await copyLink(link, destinationLink)
        } else {
          await copyExternalEntry(link, destinationLink, '')
        }
        const target = await realpath(link).catch(() => undefined)
        if (target !== undefined && (await stat(target)).isDirectory()) allowedRoots.push(target)
      }

      const binSource = join(source, '.bin')
      const binDestination = join(destination, '.bin')
      if (allowedRoots.length === 0 || !existsSync(binSource)) return
      await mkdir(binDestination, { recursive: true })
      for (const entry of await readdir(binSource, { withFileTypes: true })) {
        const from = join(binSource, entry.name)
        const target = await realpath(from).catch(() => undefined)
        if (target === undefined || !allowedRoots.some(root => sameOrInside(root, target))) continue
        await copyLink(from, join(binDestination, entry.name))
      }
    }

    const copyWorkspaceEntry = async (source, destination, relativePath, isDirectory) => {
      const info = await lstat(source)
      if (info.isSymbolicLink()) {
        await copyLink(source, destination)
        return
      }
      if (isDirectory) {
        if (isExcludedRuntimePath(relativePath, true)) return
        await mkdir(destination, { recursive: true })
        for (const entry of await readdir(source, { withFileTypes: true })) {
          const childRelative = relativePath === '' ? entry.name : `${relativePath}/${entry.name}`
          if (entry.name === 'node_modules' && entry.isDirectory()) {
            await copyWorkspaceNodeModules(join(source, entry.name), join(destination, entry.name), source)
          } else {
            await copyWorkspaceEntry(
              join(source, entry.name),
              join(destination, entry.name),
              childRelative,
              entry.isDirectory(),
            )
          }
        }
        return
      }
      if (isExcludedRuntimePath(relativePath, false)) return
      if (info.isFile()) await copyRegular(source, destination, info.mode & 0o777)
    }

    const copyWorkspacePackage = async (source, destination) => {
      await mkdir(destination, { recursive: true })
      for (const entry of await readdir(source, { withFileTypes: true })) {
        const from = join(source, entry.name)
        const to = join(destination, entry.name)
        if (entry.isDirectory() && NON_RUNTIME_PACKAGE_TOP_LEVEL_DIRS.has(entry.name)) continue
        if (entry.name === 'node_modules' && entry.isDirectory()) {
          await copyWorkspaceNodeModules(from, to, source)
        } else {
          await copyWorkspaceEntry(from, to, entry.name, entry.isDirectory())
        }
      }
    }

    const copyExternalEntry = async (source, destination, relativePath = basename(source)) => {
      if (isExcludedExternalPath(relativePath, true)) return
      const info = await lstat(source)
      if (info.isSymbolicLink()) {
        const target = await readlink(source)
        await mkdir(dirname(destination), { recursive: true })
        await symlink(target, destination)
        const resolved = resolve(dirname(source), target)
        if (resolved === sourceRepo || inside(sourceRepo, resolved)) await enqueuePath(resolved)
        return
      }
      if (info.isDirectory()) {
        await mkdir(destination, { recursive: true })
        for (const entry of await readdir(source, { withFileTypes: true })) {
          const from = join(source, entry.name)
          const to = join(destination, entry.name)
          if (entry.name === 'node_modules' && entry.isDirectory()) {
            await copyNodeModulesLayout(from, to)
          } else {
            await copyExternalEntry(from, to, `${relativePath}/${entry.name}`)
          }
        }
        return
      }
      if (info.isFile() && !isExcludedExternalPath(relativePath, false)) {
        await copyRegular(source, destination, info.mode & 0o777)
      }
    }

    for (const seed of SEED_PACKAGES) await enqueuePath(join(sourceRepo, seed))
    while (queuedRoots.length > 0) {
      const canonical = queuedRoots.shift()
      if (copiedRoots.has(canonical)) continue
      copiedRoots.add(canonical)
      const rel = relative(sourceRepo, canonical)
      const destination = join(staging, rel)
      if (/^(?:apps|packages|vendor|native)[\\/]/u.test(rel)) {
        await copyWorkspacePackage(canonical, destination)
      } else if (rel.startsWith(`node_modules${sep}.pnpm${sep}`)) {
        await copyExternalEntry(canonical, destination, '')
      } else {
        fail(`unsupported dependency target outside workspace or pnpm store: ${rel}`)
      }
    }
    for (const canonical of queuedFiles) {
      const rel = relative(sourceRepo, canonical)
      if (isExcludedRuntimePath(rel, false)) continue
      const destination = join(staging, rel)
      await copyRegular(canonical, destination, await fileMode(canonical))
    }

    const rootPackage = join(sourceRepo, 'package.json')
    if (existsSync(rootPackage)) {
      await copyRegular(rootPackage, join(staging, 'package.json'), await fileMode(rootPackage))
    }

    const deploySource = join(sourceRepo, 'deploy', 'pqagent-web')
    const deployDestination = join(staging, 'deploy', 'pqagent-web')
    const copyDeployEntry = async (source, destination, relativePath) => {
      if (isExcludedRuntimePath(relativePath, true)) return
      const info = await lstat(source)
      if (info.isSymbolicLink()) {
        await copyLink(source, destination)
        return
      }
      if (info.isDirectory()) {
        await mkdir(destination, { recursive: true })
        for (const entry of await readdir(source, { withFileTypes: true })) {
          await copyDeployEntry(
            join(source, entry.name),
            join(destination, entry.name),
            `${relativePath}/${entry.name}`,
          )
        }
        return
      }
      if (!info.isFile()) return
      if (!/\.(?:sh|mjs|conf)$/u.test(relativePath) && basename(source) !== 'prompt.txt') return
      await copyRegular(source, destination, info.mode & 0o777)
    }
    await copyDeployEntry(deploySource, deployDestination, 'deploy/pqagent-web')

    await mkdir(join(staging, 'bin'), { recursive: true })
    await copyRegular(options.nodeBin, join(staging, 'bin', 'node'), await fileMode(options.nodeBin))
    const landlockDestination = join(staging, LANDLOCK_RELATIVE)
    await mkdir(dirname(landlockDestination), { recursive: true })
    await copyRegular(canonicalLandlock, landlockDestination, await fileMode(canonicalLandlock))

    for (const required of [
      CLI_RELATIVE,
      PATCH_RELATIVE,
      'bin/node',
      LANDLOCK_RELATIVE,
      'deploy/pqagent-web/entrypoint.mjs',
      'deploy/pqagent-web/prompt.txt',
      'deploy/pqagent-web/verify.mjs',
    ]) {
      if (!existsSync(join(staging, required))) fail(`pruned runtime is missing ${required}`)
    }
    const skillRoot = join(staging, SKILLS_RELATIVE)
    const skills = (await readdir(skillRoot, { withFileTypes: true }))
      .filter(entry => entry.isDirectory())
      .map(entry => entry.name)
      .sort()
    if (JSON.stringify(skills) !== JSON.stringify(EXPECTED_SKILLS)) {
      fail(`pruned runtime must contain exactly 12 expected skills, found ${skills.length}`)
    }
    for (const skill of skills) {
      await access(join(skillRoot, skill, 'SKILL.md')).catch(() => fail(`skill ${skill} is missing SKILL.md`))
    }

    if (options.validate) {
      const stagedNode = join(staging, 'bin', 'node')
      const cli = join(staging, CLI_RELATIVE)
      const help = spawnSync(stagedNode, [cli, '--help'], {
        cwd: staging,
        encoding: 'utf8',
        timeout: 120_000,
        maxBuffer: 8 * 1024 * 1024,
      })
      if (help.status !== 0 || help.stdout.trim() === '') {
        fail(`staged CLI --help failed: ${help.error?.message ?? help.stderr.trim()}`)
      }
      const cryptoHome = await mkdtemp(join(tmpdir(), 'pqagent-runtime-check-'))
      try {
        const dump = spawnSync(stagedNode, [
          cli,
          '--profile',
          'web',
          '--patch',
          join(staging, PATCH_RELATIVE),
          '--dump-config',
        ], {
          cwd: staging,
          env: { ...process.env, CRYPTO_HOME: cryptoHome },
          encoding: 'utf8',
          timeout: 120_000,
          maxBuffer: 16 * 1024 * 1024,
        })
        if (dump.status !== 0 || dump.stdout.trim() === '') {
          fail(`staged Web profile config check failed: ${dump.error?.message ?? dump.stderr.trim()}`)
        }
      } finally {
        await rm(cryptoHome, { recursive: true, force: true })
      }
    }

    if (existsSync(requestedOutput)) {
      await rmdir(requestedOutput)
    }
    await rename(staging, requestedOutput)
    committed = true
    const bytes = await runtimeSize(requestedOutput)
    process.stdout.write(`package-runtime: staged ${requestedOutput}\n`)
    process.stdout.write(`package-runtime: size ${(bytes / 1024 / 1024).toFixed(1)} MiB (${bytes} bytes)\n`)
  } finally {
    if (!committed) await rm(staging, { recursive: true, force: true })
  }
}

async function main() {
  const args = parseArgs(process.argv.slice(2))
  if (args.help) {
    process.stdout.write(usage())
    return
  }
  if (args.output === '') fail('--output is required; run --help')
  await stageRuntime(args)
}

const invokedAsEntrypoint = process.argv[1] !== undefined
  && fileURLToPath(import.meta.url) === resolve(process.argv[1])

if (invokedAsEntrypoint) {
  main().catch((error) => {
    process.stderr.write(`${error instanceof Error ? error.message : 'package-runtime: failed'}\n`)
    process.exitCode = 1
  })
}
