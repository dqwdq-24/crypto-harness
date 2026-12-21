import { mkdir, mkdtemp, realpath, rm, symlink, writeFile } from 'node:fs/promises'
import { homedir, tmpdir } from 'node:os'
import { join, resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  AGENTS_HOME_DIR_NAME,
  CRYPTO_HOME_ENV,
  DEFAULT_AGENTS_HOME_DISPLAY,
  DEFAULT_DSH_HOME_DISPLAY,
  DSH_HOME_DIR_NAME,
  DSH_HOME_ENV,
  LEGACY_DSH_HOME_DIR_NAME,
  LEGACY_DSH_HOME_DISPLAY,
  agentsHomeDisplay,
  canonicalizeWatchPath,
  defaultAgentsHome,
  defaultDshHome,
  defaultHarnessHome,
  dshCachePath,
  dshHomeDisplay,
  dshHomePath,
  dshPath,
  expandHomePath,
  harnessHomeMigrationNotice,
  HomePathError,
  resolveAgentsHome,
  resolveDshHome,
  resolveHarnessHome,
} from '@deepseek-ai/dsh-home-paths'

const temporaryHomes: string[] = []

async function temporaryHome(): Promise<string> {
  const root = await mkdtemp(join(tmpdir(), 'crypto-home-paths-'))
  temporaryHomes.push(root)
  return root
}

afterEach(async () => {
  vi.unstubAllEnvs()
  await Promise.all(temporaryHomes.splice(0).map(root => rm(root, { recursive: true, force: true })))
})

describe('harness home resolution', () => {
  it('owns the current and legacy default directory names', () => {
    expect(DSH_HOME_DIR_NAME).toBe('.crypto-harness')
    expect(LEGACY_DSH_HOME_DIR_NAME).toBe('.dsh')
    expect(DEFAULT_DSH_HOME_DISPLAY).toBe('~/.crypto-harness')
    expect(LEGACY_DSH_HOME_DISPLAY).toBe('~/.dsh')
    expect(defaultHarnessHome()).toBe(join(homedir(), '.crypto-harness'))
    expect(defaultDshHome()).toBe(defaultHarnessHome())
  })

  it('expands tilde paths without changing non-tilde paths', () => {
    expect(expandHomePath('~')).toBe(homedir())
    expect(expandHomePath('~/.dsh')).toBe(join(homedir(), '.dsh'))
    expect(expandHomePath('~\\.dsh')).toBe(join(homedir(), '.dsh'))
    expect(expandHomePath('/tmp/.dsh')).toBe('/tmp/.dsh')
    expect(expandHomePath('~other/.dsh')).toBe('~other/.dsh')
  })

  it('resolves an explicit path before CRYPTO_HOME, DSH_HOME, and the default', async () => {
    const root = await temporaryHome()
    expect(resolveHarnessHome('/tmp/explicit-home', {
      [CRYPTO_HOME_ENV]: '~/crypto-home',
      [DSH_HOME_ENV]: '~/dsh-home',
    }, root)).toEqual({ kind: 'configured', path: resolve('/tmp/explicit-home') })
    expect(resolveHarnessHome(undefined, {
      [CRYPTO_HOME_ENV]: '~/crypto-home',
      [DSH_HOME_ENV]: '~/dsh-home',
    }, root)).toEqual({
      kind: 'environment',
      path: join(homedir(), 'crypto-home'),
      envName: 'CRYPTO_HOME',
    })
    expect(resolveHarnessHome(undefined, { [DSH_HOME_ENV]: '~/dsh-home' }, root)).toEqual({
      kind: 'environment',
      path: join(homedir(), 'dsh-home'),
      envName: 'DSH_HOME',
    })
    expect(resolveHarnessHome(undefined, {}, root)).toEqual({
      kind: 'default',
      path: join(root, '.crypto-harness'),
    })
  })

  it('treats blank CRYPTO_HOME as unset and keeps a nonblank DSH_HOME working', async () => {
    const root = await temporaryHome()
    expect(resolveDshHome(undefined, {
      [CRYPTO_HOME_ENV]: '',
      [DSH_HOME_ENV]: '~/dsh-home',
    }, root)).toBe(join(homedir(), 'dsh-home'))
    expect(resolveDshHome(undefined, {
      [CRYPTO_HOME_ENV]: '   ',
      [DSH_HOME_ENV]: '~/dsh-home',
    }, root)).toBe(join(homedir(), 'dsh-home'))
    expect(resolveHarnessHome(undefined, {
      [CRYPTO_HOME_ENV]: '',
      [DSH_HOME_ENV]: '   ',
    }, root)).toEqual({ kind: 'default', path: join(root, '.crypto-harness') })
  })

  it('reads an existing legacy default only while the current default is absent', async () => {
    const root = await temporaryHome()
    const legacy = join(root, '.dsh')
    const current = join(root, '.crypto-harness')
    await mkdir(legacy)

    const migrated = resolveHarnessHome(undefined, {}, root)
    expect(migrated).toEqual({ kind: 'legacy-default', path: legacy, defaultPath: current })
    expect(resolveDshHome(undefined, {}, root)).toBe(legacy)
    expect(harnessHomeMigrationNotice(migrated)).toBe(
      `Crypto Harness: using legacy data directory ${JSON.stringify(legacy)}; `
        + `move its contents to ${JSON.stringify(current)} or set CRYPTO_HOME to choose a permanent location.\n`,
    )

    await mkdir(current)
    const currentWins = resolveHarnessHome(undefined, {}, root)
    expect(currentWins).toEqual({ kind: 'default', path: current })
    expect(harnessHomeMigrationNotice(currentWins)).toBeUndefined()
  })

  it('prefers an explicit compatibility environment value over a legacy default directory', async () => {
    const root = await temporaryHome()
    await mkdir(join(root, '.dsh'))
    const selected = resolveHarnessHome(undefined, { [DSH_HOME_ENV]: join(root, 'configured') }, root)
    expect(selected).toEqual({
      kind: 'environment',
      path: join(root, 'configured'),
      envName: 'DSH_HOME',
    })
    expect(harnessHomeMigrationNotice(selected)).toBeUndefined()
  })

  it('rejects blank, NUL-containing, and unsupported named-user tilde paths clearly', async () => {
    const root = await temporaryHome()
    expect(() => resolveHarnessHome('', {}, root)).toThrow(HomePathError)
    expect(() => resolveHarnessHome('', {}, root)).toThrow('configured Harness home must not be blank')
    expect(() => resolveHarnessHome(undefined, { [CRYPTO_HOME_ENV]: '/tmp/bad\0path' }, root))
      .toThrow('CRYPTO_HOME must not contain a NUL byte')
    expect(() => resolveHarnessHome(undefined, { [DSH_HOME_ENV]: '~other/home' }, root))
      .toThrow('DSH_HOME uses an unsupported named-user tilde form')
    try {
      resolveHarnessHome('', {}, root)
    } catch (error) {
      expect(error).toMatchObject({ name: 'HomePathError', code: 'INVALID_HOME_PATH' })
    }
  })

  it('joins child segments onto the selected home', async () => {
    const root = await temporaryHome()
    vi.stubEnv(CRYPTO_HOME_ENV, join(root, 'crypto-home'))
    expect(dshHomePath()).toBe(join(root, 'crypto-home'))
    expect(dshHomePath('storages', 'cache')).toBe(join(root, 'crypto-home', 'storages', 'cache'))
    vi.stubEnv(CRYPTO_HOME_ENV, '')
    vi.stubEnv(DSH_HOME_ENV, join(root, 'dsh-home'))
    expect(dshHomePath()).toBe(join(root, 'dsh-home'))
  })

  it('labels defaults and selected environment variables symbolically', async () => {
    const root = await temporaryHome()
    const current = join(root, '.crypto-harness')
    const legacy = join(root, '.dsh')
    await mkdir(legacy)
    expect(dshHomeDisplay(current, {}, root)).toBe('~/.crypto-harness')
    expect(dshHomeDisplay(join(root, 'crypto-home'), { [CRYPTO_HOME_ENV]: join(root, 'crypto-home') }, root)).toBe('$CRYPTO_HOME')
    expect(dshHomeDisplay(join(root, 'dsh-home'), { [DSH_HOME_ENV]: join(root, 'dsh-home') }, root)).toBe('$DSH_HOME')
    expect(dshHomeDisplay(legacy, {}, root)).toBe('~/.dsh')
    expect(dshHomeDisplay(legacy, { [DSH_HOME_ENV]: legacy }, root)).toBe('~/.dsh')
    expect(dshHomeDisplay(join(root, 'explicit'), {}, root)).toBe('$CRYPTO_HOME')
  })

  it.each([
    ['CRYPTO_HOME', join(homedir(), 'env-crypto-home')],
    ['DSH_HOME', join(homedir(), 'env-dsh-home')],
  ] as const)('resolves cache and category paths from %s', async (name, expectedHome) => {
    vi.stubEnv(name, expectedHome)
    expect(dshCachePath()).toBe(join(expectedHome, 'cache'))
    expect(dshCachePath('models', 'index.json')).toBe(join(expectedHome, 'cache', 'models', 'index.json'))
    for (const category of ['config', 'data', 'state', 'cache', 'backup'] as const) {
      expect(dshPath(category)).toBe(join(expectedHome, category))
      expect(dshPath(category, 'owner', 'file.json')).toBe(join(expectedHome, category, 'owner', 'file.json'))
    }
  })

  it('resolves cache paths from the default when both environment overrides are unset', () => {
    vi.stubEnv(CRYPTO_HOME_ENV, '')
    vi.stubEnv(DSH_HOME_ENV, '')
    const expectedHome = resolveDshHome()
    expect(dshCachePath()).toBe(join(expectedHome, 'cache'))
    expect(dshCachePath('models', 'index.json')).toBe(join(expectedHome, 'cache', 'models', 'index.json'))
  })

  it('resolves configured cache and category homes before the environment', () => {
    vi.stubEnv(DSH_HOME_ENV, '~/env-dsh')
    try {
      expect(dshCachePath({ dshHome: '~/explicit-dsh' })).toBe(join(homedir(), 'explicit-dsh', 'cache'))
      expect(dshCachePath({ dshHome: './explicit-dsh' }, 'attachments', 'request-images'))
        .toBe(resolve('./explicit-dsh/cache/attachments/request-images'))
      expect(dshCachePath({}, 'attachments')).toBe(join(homedir(), 'env-dsh', 'cache', 'attachments'))
      expect(dshPath({ category: 'state', dshHome: '~/explicit-dsh' }, 'logs'))
        .toBe(join(homedir(), 'explicit-dsh', 'state', 'logs'))
      expect(dshPath({ category: 'data', dshHome: undefined })).toBe(join(homedir(), 'env-dsh', 'data'))
    } finally {
      vi.unstubAllEnvs()
    }
  })

  it('rejects a blank explicit category home', () => {
    expect(() => dshPath({ category: 'cache', dshHome: '' })).toThrow('configured Harness home must not be blank')
  })
})

describe('shared agent configuration resolution', () => {
  it('owns the shared default agents home directory name', () => {
    expect(AGENTS_HOME_DIR_NAME).toBe('.agents')
    expect(DEFAULT_AGENTS_HOME_DISPLAY).toBe('~/.agents')
    expect(defaultAgentsHome()).toBe(join(homedir(), '.agents'))
  })

  it('resolves an explicit agents home before DSH_AGENTS_HOME and the default', () => {
    const envHome = join(homedir(), 'env-agents')
    expect(resolveAgentsHome('/tmp/explicit-agents', { DSH_AGENTS_HOME: '~/env-agents' })).toBe(resolve('/tmp/explicit-agents'))
    expect(resolveAgentsHome(undefined, { DSH_AGENTS_HOME: '~/env-agents' })).toBe(envHome)
    expect(resolveAgentsHome(undefined, {})).toBe(defaultAgentsHome())
  })

  it('treats an empty or whitespace-only DSH_AGENTS_HOME as unset', () => {
    expect(resolveAgentsHome(undefined, { DSH_AGENTS_HOME: '' })).toBe(defaultAgentsHome())
    expect(resolveAgentsHome(undefined, { DSH_AGENTS_HOME: '   ' })).toBe(defaultAgentsHome())
  })

  it('labels a resolved agents home by whether it is the default root', () => {
    expect(agentsHomeDisplay(resolve(defaultAgentsHome()))).toBe('~/.agents')
    expect(agentsHomeDisplay('/some/other/root')).toBe('$DSH_AGENTS_HOME')
  })
})

describe('watch path canonicalization', () => {
  it('canonicalizes a watcher ancestor while preserving a missing suffix', async () => {
    const root = await temporaryHome()
    const target = join(root, 'target')
    const alias = join(root, 'alias')
    try {
      await mkdir(target)
      await symlink(target, alias, process.platform === 'win32' ? 'junction' : 'dir')
      await expect(canonicalizeWatchPath(alias)).resolves.toBe(await realpath(target))
      await expect(canonicalizeWatchPath(join(alias, 'later', 'config.yml'))).resolves.toBe(
        join(await realpath(target), 'later', 'config.yml'),
      )
      const file = join(root, 'file')
      await writeFile(file, 'not a directory')
      await expect(canonicalizeWatchPath(join(file, 'child'))).rejects.toMatchObject({ code: 'ENOTDIR' })
    } finally {
      await rm(root, { recursive: true, force: true })
    }
  })
})
