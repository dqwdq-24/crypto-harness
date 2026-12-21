import { spawnSync } from 'node:child_process'
import { chmod, cp, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { Context } from '@deepseek-ai/cordis'
import SkillRegistry from '@deepseek-ai/dsh-skill'
import { afterEach, describe, expect, it } from 'vitest'
import * as SkillCryptanalysis from '../src/index.ts'

const assets = fileURLToPath(new URL('../assets/', import.meta.url))
const python = (() => {
  if (process.platform === 'win32') return undefined
  const probe = spawnSync('python3', ['-c', 'import sys; print(sys.executable)'], { encoding: 'utf8' })
  return probe.status === 0 ? probe.stdout.trim() : undefined
})()
const expectedSkills = [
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
]
const cleanups: Array<() => Promise<void>> = []

afterEach(async () => {
  await Promise.all(cleanups.splice(0).reverse().map(cleanup => cleanup()))
})

async function context(assetRoot?: string) {
  const ctx = new Context()
  cleanups.push(() => ctx.fiber.dispose())
  await ctx.plugin(SkillRegistry)
  const fiber = await ctx.plugin(SkillCryptanalysis, assetRoot === undefined ? {} : { assetRoot })
  return { ctx, fiber }
}

describe('bundled cryptanalysis skills', () => {
  it('discovers all 12 packaged skills through the shared skill catalog', async () => {
    const { ctx } = await context()
    const catalog = await ctx.skills.list()
    expect(catalog.map(skill => skill.name)).toEqual(expectedSkills)
    expect(catalog).toHaveLength(12)
    for (const skill of catalog) {
      expect(skill.description.trim()).not.toBe('')
      expect(skill).toMatchObject({
        source: 'bundled',
        provider: 'dsh-cryptanalysis',
        invocation: { modelInvocable: true, userInvocable: true },
        resourceBase: {
          kind: 'directory',
          path: join(assets, skill.name).split('\\').join('/'),
        },
      })
    }
  })

  it('loads each packaged SKILL.md body without its frontmatter', async () => {
    const { ctx } = await context()
    for (const name of expectedSkills) {
      const loaded = await ctx.skills.get(name)
      const raw = await readFile(join(assets, name, 'SKILL.md'), 'utf8')
      const body = raw.replace(/^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)/u, '').trim()
      expect(loaded?.content, name).toBe(body)
      expect(loaded?.content, name).not.toMatch(/^---\r?\nname:/u)
    }
  })

  it('includes the packaged asset tree in the publishable package files', async () => {
    const manifest = JSON.parse(await readFile(
      fileURLToPath(new URL('../package.json', import.meta.url)),
      'utf8',
    )) as { files?: string[] }
    expect(manifest.files).toContain('assets')
  })

  it('discovers every direct skill directory under an alternate asset root', async () => {
    const root = await mkdtemp(join(tmpdir(), 'dsh-cryptanalysis-skills-'))
    cleanups.push(() => rm(root, { recursive: true, force: true }))
    const packaged = 'hash-cryptography-security-skill'
    await cp(join(assets, packaged), join(root, packaged), { recursive: true })
    await mkdir(join(root, 'second-workflow'))
    await writeFile(join(root, 'second-workflow', 'SKILL.md'), [
      '---',
      'name: second-workflow',
      'description: A second team-authored workflow.',
      'disable-model-invocation: true',
      '---',
      '# Second workflow',
      '',
    ].join('\n'))
    const { ctx } = await context(root)
    expect((await ctx.skills.list()).map(skill => skill.name)).toEqual([packaged, 'second-workflow'])
    expect((await ctx.skills.get('second-workflow'))).toMatchObject({
      description: 'A second team-authored workflow.',
      invocation: { modelInvocable: false, userInvocable: true },
      content: '# Second workflow',
    })
  })

  it('removes its provider and loaded candidates when the plugin is disposed', async () => {
    const { ctx, fiber } = await context()
    expect((await ctx.skills.snapshot()).complete).toBe(true)
    expect(await ctx.skills.list()).toHaveLength(12)
    await fiber.dispose()
    expect(await ctx.skills.list()).toEqual([])
    expect(await ctx.skills.get('code-based-cryptography-security-skill')).toBeUndefined()
  })

  it('rejects a relative asset root before registration', async () => {
    const ctx = new Context()
    cleanups.push(() => ctx.fiber.dispose())
    await ctx.plugin(SkillRegistry)
    expect(() => { SkillCryptanalysis.apply(ctx, { assetRoot: 'relative/assets' }) })
      .toThrow('skill-cryptanalysis: assetRoot must be an absolute directory')
    expect(await ctx.skills.list()).toEqual([])
  })
})

describe.skipIf(python === undefined)('adapted PQAgent helper scripts', () => {
  function run(script: string, args: string[], env: Record<string, string>) {
    return spawnSync(python!, ['-B', script, ...args], {
      encoding: 'utf8',
      env: { ...process.env, ...env },
    })
  }

  it.each(['check_docker.py', 'check_toolchain.py'])(
    '%s resolves its runtime from PQAGENT_ROOT and parses arguments',
    async (filename) => {
      const root = await mkdtemp(join(tmpdir(), 'dsh-pqagent-runtime-'))
      cleanups.push(() => rm(root, { recursive: true, force: true }))
      await mkdir(join(root, 'runtime'))
      await writeFile(join(root, 'runtime', 'container_inventory.py'), [
        'from argparse import ArgumentParser',
        '',
        'def main():',
        '    parser = ArgumentParser()',
        '    parser.add_argument("--case-dir")',
        '    parser.parse_args()',
        '    return 0',
        '',
      ].join('\n'))
      const script = join(assets, 'symmetric-cryptography-security-skill', 'scripts', filename)
      const result = run(script, ['--help'], { PQAGENT_ROOT: root })
      expect(result.status, result.stderr).toBe(0)
      expect(result.stdout).toContain('--case-dir')
      expect(result.stderr).not.toContain('Traceback')
    },
  )

  it('reports an actionable error when the PQAgent runtime directory is absent', async () => {
    const root = await mkdtemp(join(tmpdir(), 'dsh-pqagent-missing-runtime-'))
    cleanups.push(() => rm(root, { recursive: true, force: true }))
    const script = join(assets, 'symmetric-cryptography-security-skill', 'scripts', 'check_toolchain.py')
    const result = run(script, [], { PQAGENT_ROOT: root })
    expect(result.status).toBe(1)
    expect(result.stderr).toContain(join(root, 'runtime'))
    expect(result.stderr).toContain('set PQAGENT_ROOT')
    expect(result.stderr).not.toContain('Traceback')
  })

  it('keeps formal-tool discovery importable and resolves a root-specific manifest', async () => {
    const root = await mkdtemp(join(tmpdir(), 'dsh-pqagent-formal-'))
    cleanups.push(() => rm(root, { recursive: true, force: true }))
    const bin = join(root, 'bin')
    await mkdir(bin)
    const executable = join(bin, 'easycrypt')
    await writeFile(executable, '#!/bin/sh\necho "simulated version failure"\nexit 1\n')
    await chmod(executable, 0o755)
    await writeFile(join(root, 'source-manifest.json'), JSON.stringify({ easycrypt_commit: 'fixture-commit' }))
    const script = join(assets, 'crypto-paper-formal-verifier', 'scripts', 'check_formal_tools.py')
    const help = run(script, ['--help'], { PQAGENT_ROOT: root })
    expect(help.status, help.stderr).toBe(0)
    expect(help.stdout).toContain('usage:')

    const result = run(script, ['--root', bin, '--timeout', '1'], {
      PATH: bin,
      PQAGENT_ROOT: root,
    })
    expect(result.status, result.stderr).toBe(0)
    expect(result.stderr).not.toContain('Traceback')
    const discovered = JSON.parse(result.stdout) as {
      tools: { easycrypt: { version: string | null; version_source: string | null } }
    }
    expect(discovered.tools.easycrypt).toMatchObject({
      version: 'dev@fixture-commit',
      version_source: 'release-manifest',
    })
  })

  it('falls back without a traceback when the optional source manifest is absent', async () => {
    const root = await mkdtemp(join(tmpdir(), 'dsh-pqagent-no-manifest-'))
    cleanups.push(() => rm(root, { recursive: true, force: true }))
    const bin = join(root, 'bin')
    await mkdir(bin)
    const executable = join(bin, 'easycrypt')
    await writeFile(executable, '#!/bin/sh\necho "simulated version failure"\nexit 1\n')
    await chmod(executable, 0o755)
    const script = join(assets, 'crypto-paper-formal-verifier', 'scripts', 'check_formal_tools.py')
    const result = run(script, ['--root', bin, '--timeout', '1'], {
      PATH: bin,
      PQAGENT_ROOT: root,
    })
    expect(result.status, result.stderr).toBe(0)
    expect(result.stderr).toContain(`PQAgent source manifest is unavailable at ${join(root, 'source-manifest.json')}`)
    expect(result.stderr).toContain('falling back')
    expect(result.stderr).not.toContain('Traceback')
    const discovered = JSON.parse(result.stdout) as { tools: { easycrypt: { version: string | null } } }
    expect(discovered.tools.easycrypt.version).toBeNull()
  })
})
