/* oxlint-disable typescript/no-unsafe-assignment, typescript/no-unsafe-return -- Vitest asymmetric matchers are typed as any. */

import { access, mkdtemp, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { Context } from '@deepseek-ai/cordis'
import type { Agent } from '@deepseek-ai/dsh-agent'
import { MemorySessionDataService } from '@deepseek-ai/dsh-agent-loop-testkit'
import SessionProjectionRegistry from '@deepseek-ai/dsh-session-projection'
import SystemPrompt from '@deepseek-ai/dsh-system-prompt'
import LocalSubprocessRuntime from '@deepseek-ai/dsh-subprocess-local'
import * as NativeToolRegistry from '@deepseek-ai/dsh-tool-registry-native'
import { executeToolFixture } from '@deepseek-ai/dsh-tool-testkit'
import ToolRuntime from '@deepseek-ai/dsh-tools'
import type { ToolCallId } from '@deepseek-ai/dsh-llm'
import { brandString } from '@deepseek-ai/dsh-brand'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as CryptanalysisTools from '../src/index.ts'
import type { CryptanalysisToolConfig, Config } from '../src/index.ts'

const helper = fileURLToPath(new URL('../examples/deterministic-helper.mjs', import.meta.url))
const fixtureAgent = { id: 'cryptanalysis-fixture', session: {} } as never as Agent
const cleanups: Array<() => Promise<unknown>> = []
let callSequence = 0

afterEach(async () => {
  vi.unstubAllEnvs()
  vi.restoreAllMocks()
  for (const cleanup of cleanups.splice(0).reverse()) await cleanup()
})

function tool(root: string, overrides: Partial<CryptanalysisToolConfig> = {}): CryptanalysisToolConfig {
  return {
    name: 'cryptanalysis_helper',
    description: 'Run the deterministic local fixture and return its process output.',
    executable: process.execPath,
    baseArgs: [helper, 'echo', 'base'],
    timeoutMs: 5_000,
    terminationGraceMs: 100,
    maxOutputBytes: 4_096,
    workingDirectory: root,
    permissionMode: 'danger-full-access',
    envAllowlist: [],
    parameters: [
      { name: 'label', description: 'Label echoed by the fixture.', type: 'string', required: true, binding: { kind: 'positional' } },
      { name: 'count', description: 'Optional integer echoed after its flag.', type: 'integer', binding: { kind: 'option', flag: '--count' } },
      { name: 'verbose', description: 'Optional boolean flag.', type: 'boolean', binding: { kind: 'option', flag: '--verbose' } },
    ],
    ...overrides,
  }
}

interface SetupOptions {
  readonly config?: (root: string) => Config
  readonly standingMode?: 'read-only' | 'workspace-write' | 'danger-full-access'
  readonly approval?: 'allowed-once' | 'rejected'
}

async function setup(options: SetupOptions = {}) {
  const root = await mkdtemp(join(tmpdir(), 'dsh-cryptanalysis-tool-'))
  cleanups.push(() => rm(root, { recursive: true, force: true }))
  const ctx = new Context()
  cleanups.push(() => ctx.fiber.dispose())
  const standingMode = options.standingMode ?? 'danger-full-access'
  const approve = vi.fn(async () => options.approval ?? 'allowed-once')
  const confine = vi.fn(async (argv: readonly string[]) => ({
    argv: [...argv],
    enforcement: 'full' as const,
    denialSignatures: [],
    runnerFailureRules: [],
  }))
  await ctx.plugin({
    name: 'cryptanalysis-fixture-services',
    apply(inner) {
      inner.provide('sandboxPolicy', { resolve: () => ({ mode: standingMode, workspaceRoot: root }) } as never)
      inner.provide('approval', { request: approve } as never)
      if (standingMode !== 'danger-full-access' || options.config === undefined) {
        inner.provide('sandbox', { confine } as never)
      }
    },
  })
  await ctx.plugin(MemorySessionDataService)
  await ctx.plugin(SessionProjectionRegistry)
  await ctx.plugin(SystemPrompt)
  await ctx.plugin(ToolRuntime)
  await ctx.plugin(NativeToolRegistry)
  await ctx.plugin(LocalSubprocessRuntime)
  const config = options.config?.(root) ?? { tools: [tool(root)] }
  const fiber = await ctx.plugin(CryptanalysisTools, config)
  return { root, ctx, fiber, approve, confine }
}

function execute(
  ctx: Context,
  args: unknown,
  options: { signal?: AbortSignal; name?: string; agent?: Agent } = {},
) {
  return executeToolFixture(ctx, {
    callId: brandString<ToolCallId>(`cryptanalysis-${++callSequence}`),
    signal: options.signal ?? new AbortController().signal,
    name: options.name ?? 'cryptanalysis_helper',
    arguments: args,
    ...options.agent === undefined ? {} : { agent: options.agent },
  })
}

function failure(result: Awaited<ReturnType<typeof execute>>) {
  expect(result.isError).toBe(true)
  if (!result.isError) throw new Error('expected a failed tool result')
  return result.error.info
}

async function waitForFile(path: string, timeoutMs = 3_000): Promise<void> {
  const end = Date.now() + timeoutMs
  while (Date.now() < end) {
    try {
      await access(path)
      return
    } catch (_notReady) {
      await new Promise<void>(resolve => setTimeout(resolve, 20))
    }
  }
  throw new Error(`fixture was not ready within ${timeoutMs}ms: ${path}`)
}

describe('tool-cryptanalysis-local', () => {
  it('registers the configured tool and maps validated arguments to separate argv elements', async () => {
    const { ctx } = await setup()
    expect(ctx.tools.get('cryptanalysis_helper')).toMatchObject({
      name: 'cryptanalysis_helper',
      description: 'Run the deterministic local fixture and return its process output.',
      parameters: {
        type: 'object',
        required: ['label'],
        properties: {
          label: { type: 'string', description: 'Label echoed by the fixture.' },
          count: { type: 'integer', description: 'Optional integer echoed after its flag.' },
          verbose: { type: 'boolean', description: 'Optional boolean flag.' },
        },
      },
    })
    const result = await execute(ctx, { label: 'sample value; $(not-a-shell)', count: 3, verbose: true })
    expect(result.isError).toBe(false)
    expect(result.value).toEqual({
      exitCode: 0,
      stdout: `${JSON.stringify(['base', 'sample value; $(not-a-shell)', '--count', '3', '--verbose'])}\n`,
      stderr: '',
    })
  })

  it('forwards only explicitly allowlisted environment values', async () => {
    vi.stubEnv('CRYPTANALYSIS_FIXTURE_SECRET', 'allowed-value')
    vi.stubEnv('CRYPTANALYSIS_UNLISTED_SECRET', 'must-not-reach-child')
    const { ctx } = await setup({
      config: root => ({
        tools: [tool(root, {
          baseArgs: [helper, 'env', 'CRYPTANALYSIS_FIXTURE_SECRET', 'CRYPTANALYSIS_UNLISTED_SECRET'],
          envAllowlist: ['CRYPTANALYSIS_FIXTURE_SECRET'],
          parameters: [],
        })],
      }),
    })
    const result = await execute(ctx, {})
    expect(result.isError).toBe(false)
    expect(result.value).toEqual({
      exitCode: 0,
      stdout: `${JSON.stringify({
        CRYPTANALYSIS_FIXTURE_SECRET: 'allowed-value',
        CRYPTANALYSIS_UNLISTED_SECRET: null,
      })}\n`,
      stderr: '',
    })
  })

  it('rejects unknown, missing, and mistyped model arguments', async () => {
    const { ctx } = await setup()
    for (const args of [{}, { label: 'ok', extra: true }, { label: 7 }]) {
      expect(failure(await execute(ctx, args))).toMatchObject({ name: 'ToolArgsError', code: 'INVALID_ARGS' })
    }
  })

  it('reports a non-zero exit as a structured tool failure with bounded process output', async () => {
    const { ctx } = await setup({
      config: root => ({ tools: [tool(root, { baseArgs: [helper, 'exit', '7'], parameters: [] })] }),
    })
    const result = await execute(ctx, {})
    expect(failure(result)).toMatchObject({ name: 'CryptanalysisToolError', code: 'CRYPTANALYSIS_EXIT_NONZERO' })
    expect(result.content[0]).toMatchObject({ type: 'text', text: expect.stringContaining('exited with code 7') })
  })

  it('fails closed when a captured stdout stream exceeds maxOutputBytes', async () => {
    const { ctx } = await setup({
      config: root => ({
        tools: [tool(root, {
          baseArgs: [helper, 'large', '64'],
          maxOutputBytes: 16,
          parameters: [],
        })],
      }),
    })
    const result = await execute(ctx, {})
    expect(failure(result)).toMatchObject({ name: 'CryptanalysisToolError', code: 'CRYPTANALYSIS_OUTPUT_LIMIT' })
    expect(result.content[0]).toMatchObject({ type: 'text', text: expect.stringContaining('maxOutputBytes limit of 16 bytes') })
  })

  it('kills and waits for a process that exceeds timeoutMs', async () => {
    const { ctx, root } = await setup({
      config: dir => ({
        tools: [tool(dir, {
          baseArgs: [helper, 'sleep', join(dir, 'timeout-ready')],
          timeoutMs: 200,
          parameters: [],
        })],
      }),
    })
    const started = Date.now()
    const result = await execute(ctx, {})
    expect(failure(result)).toMatchObject({ name: 'CryptanalysisToolError', code: 'CRYPTANALYSIS_TIMEOUT' })
    expect(Date.now() - started).toBeLessThan(3_000)
    await expect(access(join(root, 'timeout-ready'))).resolves.toBeUndefined()
  })

  it('terminates and waits for a running process when the caller cancels', async () => {
    const { ctx, root } = await setup({
      config: dir => ({
        tools: [tool(dir, {
          baseArgs: [helper, 'sleep', join(dir, 'cancel-ready')],
          parameters: [],
        })],
      }),
    })
    const controller = new AbortController()
    const pending = execute(ctx, {}, { signal: controller.signal })
    await waitForFile(join(root, 'cancel-ready'))
    controller.abort()
    expect(failure(await pending)).toMatchObject({ name: 'AbortError', code: 'ABORTED' })
  })

  it('requires shared approval before widening a session policy and runs only at the configured mode', async () => {
    const { ctx, approve, confine } = await setup({
      standingMode: 'read-only',
      config: root => ({ tools: [tool(root, { permissionMode: 'workspace-write' })] }),
    })
    const result = await execute(ctx, { label: 'approved' }, { agent: fixtureAgent })
    expect(result.isError).toBe(false)
    expect(approve).toHaveBeenCalledWith(expect.objectContaining({
      toolName: 'cryptanalysis_helper',
      reason: expect.stringContaining('escalate sandbox to workspace-write'),
    }))
    expect(confine).toHaveBeenCalledWith(
      [process.execPath, helper, 'echo', 'base', 'approved'],
      expect.objectContaining({ mode: 'workspace-write' }),
      expect.any(AbortSignal),
    )
  })

  it('does not start a process when widening is rejected', async () => {
    const { ctx, confine } = await setup({
      standingMode: 'read-only',
      approval: 'rejected',
      config: root => ({ tools: [tool(root, { permissionMode: 'workspace-write' })] }),
    })
    const result = await execute(ctx, { label: 'denied' }, { agent: fixtureAgent })
    expect(result.isError).toBe(true)
    expect(confine).not.toHaveBeenCalled()
    expect((result as { error?: { info?: { code?: string } } }).error?.info?.code).toBe('SANDBOX_ESCALATION_REJECTED')
  })

  it('fails at load with field-specific errors for a missing executable or directory', async () => {
    const first = await mkdtemp(join(tmpdir(), 'dsh-cryptanalysis-config-'))
    cleanups.push(() => rm(first, { recursive: true, force: true }))
    for (const missing of [
      { field: 'executable', override: { executable: join(first, 'missing-tool') } },
      { field: 'workingDirectory', override: { workingDirectory: join(first, 'missing-directory') } },
    ] as const) {
      const ctx = new Context()
      cleanups.push(() => ctx.fiber.dispose())
      await ctx.plugin({
        name: 'cryptanalysis-invalid-config-services',
        apply(inner) {
          inner.provide('sandboxPolicy', { resolve: () => ({ mode: 'danger-full-access', workspaceRoot: first }) } as never)
        },
      })
      await ctx.plugin(MemorySessionDataService)
      await ctx.plugin(SessionProjectionRegistry)
      await ctx.plugin(SystemPrompt)
      await ctx.plugin(ToolRuntime)
      await ctx.plugin(NativeToolRegistry)
      await ctx.plugin(LocalSubprocessRuntime)
      await expect(ctx.plugin(CryptanalysisTools, { tools: [tool(first, missing.override)] }))
        .rejects.toMatchObject({
          name: 'CryptanalysisToolError',
          code: 'CRYPTANALYSIS_INVALID_CONFIG',
          message: expect.stringContaining(`tools[0].${missing.field}`),
        })
      expect(ctx.tools.get('cryptanalysis_helper')).toBeUndefined()
    }
  })

  it('validates configuration shape before registration', () => {
    expect(() => Reflect.apply(CryptanalysisTools.Config, undefined, [{}])).toThrow('tools')
    expect(() => Reflect.apply(CryptanalysisTools.Config, undefined, [{
      tools: [tool(process.cwd(), { permissionMode: 'unknown' as never })],
    }])).toThrow()
  })

  it('removes all registrations when the plugin is disposed', async () => {
    const { ctx, fiber } = await setup()
    expect(ctx.tools.get('cryptanalysis_helper')).toBeDefined()
    await fiber.dispose()
    expect(ctx.tools.get('cryptanalysis_helper')).toBeUndefined()
  })
})
