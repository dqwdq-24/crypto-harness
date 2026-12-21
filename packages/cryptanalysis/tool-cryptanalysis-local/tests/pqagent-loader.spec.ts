import { chmod, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { delimiter, join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { FiberState, type Context } from '@deepseek-ai/cordis'
import { MemorySessionDataService } from '@deepseek-ai/dsh-agent-loop-testkit'
import { boot, loadOverlayPatches } from '@deepseek-ai/dsh-app-boot'
import { brandString } from '@deepseek-ai/dsh-brand'
import type { ToolCallId } from '@deepseek-ai/dsh-llm'
import type { SandboxPolicy } from '@deepseek-ai/dsh-sandbox'
import SessionProjectionRegistry from '@deepseek-ai/dsh-session-projection'
import LocalSubprocessRuntime from '@deepseek-ai/dsh-subprocess-local'
import SystemPrompt from '@deepseek-ai/dsh-system-prompt'
import * as NativeToolRegistry from '@deepseek-ai/dsh-tool-registry-native'
import { executeToolFixture } from '@deepseek-ai/dsh-tool-testkit'
import ToolRuntime from '@deepseek-ai/dsh-tools'
import { afterEach, describe, expect, it, vi } from 'vitest'

const overlayPath = fileURLToPath(new URL('../../bundle-cryptanalysis/pqagent.patch.yml', import.meta.url))
const pluginUrl = new URL('../src/index.ts', import.meta.url).href
const cleanups: Array<() => Promise<unknown>> = []
let callSequence = 0

afterEach(async () => {
  for (const cleanup of cleanups.splice(0).reverse()) await cleanup()
  vi.unstubAllEnvs()
  vi.restoreAllMocks()
})

interface Confinement {
  readonly argv: readonly string[]
  readonly policy: SandboxPolicy
}

async function temporaryRoot(): Promise<string> {
  const root = await mkdtemp(join(tmpdir(), 'dsh-pqagent-loader-'))
  cleanups.push(() => rm(root, { recursive: true, force: true }))
  return root
}

function shellQuote(value: string): string {
  return `'${value.replaceAll("'", "'\\''")}'`
}

async function fakeExecutable(path: string, log: string, output: string): Promise<void> {
  await writeFile(path, [
    '#!/bin/sh',
    `printf '%s\\n' "$PWD" > ${shellQuote(log)}`,
    `printf '%s\\n' "$@" >> ${shellQuote(log)}`,
    `printf '%s\\n' ${shellQuote(output)}`,
    '',
  ].join('\n'))
  await chmod(path, 0o755)
}

async function preparedServices(ctx: Context, workspace: string, confinement: Confinement[]): Promise<void> {
  await ctx.plugin(MemorySessionDataService)
  await ctx.plugin(SessionProjectionRegistry)
  await ctx.plugin(SystemPrompt)
  await ctx.plugin(ToolRuntime)
  await ctx.plugin(NativeToolRegistry)
  await ctx.plugin(LocalSubprocessRuntime)
  await ctx.plugin({
    name: 'pqagent-loader-fixture-services',
    apply(inner) {
      inner.provide('sandboxPolicy', {
        resolve: () => ({ mode: 'workspace-write', workspaceRoot: workspace }),
      } as never)
      inner.provide('sandbox', {
        async confine(argv: readonly string[], policy: SandboxPolicy) {
          confinement.push({ argv: [...argv], policy })
          return {
            argv: [...argv],
            enforcement: 'full',
            denialSignatures: [],
            runnerFailureRules: [],
          }
        },
      } as never)
    },
  })
}

async function composeOverlay(root: string, workspace: string, confinement: Confinement[] = []): Promise<Context> {
  const config = join(root, 'cordis.yml')
  await writeFile(config, `${JSON.stringify([
    { id: 'tool-cryptanalysis-local', name: pluginUrl, disabled: true },
  ])}\n`)
  const ctx = await boot(
    'dsh-pqagent-test',
    config,
    loadOverlayPatches('dsh-pqagent-test', overlayPath),
    async (host) => { await preparedServices(host, workspace, confinement) },
    pathToFileURL(join(root, 'host.mjs')).href,
  )
  cleanups.push(() => ctx.fiber.dispose())
  return ctx
}

async function composeWithExpectedFailure(root: string, workspace: string): Promise<Context> {
  const stderr = vi.spyOn(process.stderr, 'write').mockImplementation(() => true)
  try {
    return await composeOverlay(root, workspace)
  } finally {
    stderr.mockRestore()
  }
}

function execute(ctx: Context, name: string, args: Record<string, unknown>) {
  return executeToolFixture(ctx, {
    callId: brandString<ToolCallId>(`pqagent-loader-${++callSequence}`),
    signal: new AbortController().signal,
    name,
    arguments: args,
  })
}

describe('pqagent.patch.yml', () => {
  it('parses to the exact opt-in doctor and read-pdf tool rows', () => {
    const workingDirectory = { __jsExpr: "process.env.PQAGENT_WORKSPACE || '/workspace/results'" }
    expect(loadOverlayPatches('test', overlayPath)).toEqual([{
      id: 'tool-cryptanalysis-local',
      disabled: false,
      config: {
        tools: [
          {
            name: 'pqagent_doctor',
            description: 'Check whether the cryptographic analysis toolchain and assessment skills are available and report missing or broken components.',
            executable: 'pqagent',
            baseArgs: ['doctor'],
            parameters: [],
            timeoutMs: 120000,
            terminationGraceMs: 1000,
            maxOutputBytes: 262144,
            workingDirectory,
            permissionMode: 'read-only',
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
            workingDirectory,
            permissionMode: 'workspace-write',
            envAllowlist: [],
          },
        ],
      },
    }])
  })
})

describe.skipIf(process.platform === 'win32')('pqagent Loader composition', () => {
  it('loads the overlay and maps both tools to confined argv and the configured workspace', async () => {
    const root = await temporaryRoot()
    const bin = join(root, 'bin')
    const workspace = join(root, 'workspace')
    const doctorLog = join(root, 'doctor.log')
    const pdfLog = join(root, 'read-pdf.log')
    await mkdir(bin)
    await mkdir(workspace)
    await fakeExecutable(join(bin, 'pqagent'), doctorLog, 'doctor ok')
    await fakeExecutable(join(bin, 'pqagent-read-pdf'), pdfLog, 'pdf ok')
    vi.stubEnv('PATH', `${bin}${delimiter}${process.env.PATH ?? ''}`)
    vi.stubEnv('PQAGENT_WORKSPACE', workspace)
    const confinement: Confinement[] = []

    const ctx = await composeOverlay(root, workspace, confinement)
    expect(ctx.tools.get('pqagent_doctor')).toMatchObject({
      description: 'Check whether the cryptographic analysis toolchain and assessment skills are available and report missing or broken components.',
    })
    expect(ctx.tools.get('pqagent_read_pdf')).toBeDefined()

    const doctor = await execute(ctx, 'pqagent_doctor', {})
    expect(doctor).toMatchObject({ isError: false, value: { exitCode: 0, stdout: 'doctor ok\n', stderr: '' } })
    expect((await readFile(doctorLog, 'utf8')).trimEnd().split('\n')).toEqual([workspace, 'doctor'])
    expect(confinement[0]?.argv.slice(1)).toEqual(['doctor'])
    expect(confinement[0]?.argv[0]).toMatch(/pqagent$/u)
    expect(confinement[0]?.policy.mode).toBe('read-only')

    const pdf = join(root, 'input specification.pdf')
    const output = join(workspace, 'extracted text')
    const result = await execute(ctx, 'pqagent_read_pdf', {
      pdf,
      output,
      ocr: 'always',
      language: 'eng+chi_sim',
      maxPages: 7,
    })
    expect(result).toMatchObject({ isError: false, value: { exitCode: 0, stdout: 'pdf ok\n', stderr: '' } })
    expect((await readFile(pdfLog, 'utf8')).trimEnd().split('\n')).toEqual([
      workspace,
      pdf,
      output,
      '--ocr',
      'always',
      '--language',
      'eng+chi_sim',
      '--max-pages',
      '7',
    ])
    expect(confinement[1]?.argv.slice(1)).toEqual([
      pdf,
      output,
      '--ocr',
      'always',
      '--language',
      'eng+chi_sim',
      '--max-pages',
      '7',
    ])
    expect(confinement[1]?.argv[0]).toMatch(/pqagent-read-pdf$/u)
    expect(confinement[1]?.policy.mode).toBe('workspace-write')
  })

  it('fails Loader startup when a required executable is absent', async () => {
    const root = await temporaryRoot()
    const bin = join(root, 'empty-bin')
    const workspace = join(root, 'workspace')
    await mkdir(bin)
    await mkdir(workspace)
    vi.stubEnv('PATH', bin)
    vi.stubEnv('PQAGENT_WORKSPACE', workspace)
    const ctx = await composeWithExpectedFailure(root, workspace)
    const entry = [...ctx.loader.entries()].find(candidate => candidate.options.id === 'tool-cryptanalysis-local')
    expect(entry).toBeDefined()
    expect(entry?.fiber?.state).toBe(FiberState.FAILED)
    expect(ctx.tools.get('pqagent_doctor')).toBeUndefined()
  })

  it('fails Loader startup when the configured workspace directory is absent', async () => {
    const root = await temporaryRoot()
    const bin = join(root, 'bin')
    const workspace = join(root, 'workspace')
    const missing = join(root, 'missing-workspace')
    await mkdir(bin)
    await mkdir(workspace)
    await fakeExecutable(join(bin, 'pqagent'), join(root, 'doctor.log'), 'doctor ok')
    await fakeExecutable(join(bin, 'pqagent-read-pdf'), join(root, 'pdf.log'), 'pdf ok')
    vi.stubEnv('PATH', `${bin}${delimiter}${process.env.PATH ?? ''}`)
    vi.stubEnv('PQAGENT_WORKSPACE', missing)
    const ctx = await composeWithExpectedFailure(root, workspace)
    const entry = [...ctx.loader.entries()].find(candidate => candidate.options.id === 'tool-cryptanalysis-local')
    expect(entry).toBeDefined()
    expect(entry?.fiber?.state).toBe(FiberState.FAILED)
    expect(ctx.tools.get('pqagent_doctor')).toBeUndefined()
  })
})
