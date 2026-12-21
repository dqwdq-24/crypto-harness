/**
 * Configured local command adapters exposed as model-facing tools. Each configured tool maps validated model arguments
 * to separate argv elements, applies the caller Session's sandbox policy before widening through shared approval, and
 * runs through the managed subprocess service with bounded output and cleanup.
 * @module @deepseek-ai/dsh-tool-cryptanalysis-local
 */

import { stat } from 'node:fs/promises'
import { isAbsolute } from 'node:path'
import type { Context } from '@deepseek-ai/cordis'
import {
  approveEscalation,
  classifyRunnerFailure,
  isRunnerSpawnFailure,
  matchesSignature,
  SandboxUnavailableError,
} from '@deepseek-ai/dsh-sandbox'
import type { ConfinedArgv, SandboxMode, SandboxPolicy } from '@deepseek-ai/dsh-sandbox'
import type {} from '@deepseek-ai/dsh-sandbox-policy'
import { subprocessSpawnFailure } from '@deepseek-ai/dsh-subprocess'
import type { SubprocessOutcome, SubprocessSpawnSpec } from '@deepseek-ai/dsh-subprocess'
import { deadline, MAX_TIMER_DELAY_MS, timeoutOf } from '@deepseek-ai/dsh-timeout'
import { defineTool, ToolArgsError } from '@deepseek-ai/dsh-tools'
import type { ParameterPropertySpec, ParameterSchemaSpec, ToolRunContext } from '@deepseek-ai/dsh-tools'
import type {} from '@deepseek-ai/dsh-user-approval'
import z from '@deepseek-ai/schemastery'
import { CryptanalysisToolError } from './error.ts'

/** Stable Cordis plugin name. */
export const name = 'tool-cryptanalysis-local'

/** Services required to register tools and execute local processes under the session sandbox policy. */
export const inject = ['tools', 'subprocess', 'sandboxPolicy']

/** Model-facing scalar types supported by a configured command parameter. */
export type CryptanalysisParameterType = 'string' | 'integer' | 'number' | 'boolean'

/** How one validated model parameter becomes argv elements. */
export type CryptanalysisArgumentBinding =
  | {
    /** Pass the value as a separate argv element after this option token. Boolean true emits only the option. */
    kind: 'option'
    /** One argv token naming the option, such as `--rounds`. */
    flag: string
  }
  | {
    /** Pass the value as one positional argv element in parameter declaration order. */
    kind: 'positional'
  }

/** One model parameter and its deterministic command-line binding. */
export interface CryptanalysisParameterConfig {
  /** Model-facing parameter name. */
  name: string
  /** Model-facing explanation of the accepted value. */
  description: string
  /** JSON scalar type accepted from the model. */
  type: CryptanalysisParameterType
  /** Whether every call must supply the parameter. */
  required?: boolean
  /** How the validated value becomes one or two argv elements. */
  binding: CryptanalysisArgumentBinding
}

/** One local command exposed as a tool. */
export interface CryptanalysisToolConfig {
  /** Model-facing tool name. */
  name: string
  /** Model-facing tool description describing purpose, result, and safe-use constraints. */
  description: string
  /** Absolute executable path or bare PATH name resolved when the plugin loads. */
  executable: string
  /** Fixed argv elements inserted before model-bound arguments. */
  baseArgs: string[]
  /** Hard execution deadline in milliseconds. */
  timeoutMs: number
  /** Maximum milliseconds the subprocess provider may spend terminating the managed process range. */
  terminationGraceMs: number
  /** Maximum retained bytes for each captured output stream; overflow fails the call. */
  maxOutputBytes: number
  /** Absolute working directory for the child process. */
  workingDirectory: string
  /** Sandbox mode required by this tool. Wider standing sessions are narrowed to this mode; narrower sessions need approval. */
  permissionMode: SandboxMode
  /** Parent environment names copied explicitly after the subprocess service's normal scrub. Values are read per call. */
  envAllowlist: string[]
  /** Ordered model parameters and their argv bindings. */
  parameters: CryptanalysisParameterConfig[]
}

/** Configuration containing every local command this plugin exposes. */
export interface Config {
  /** Configured tool adapters; each contributes one model tool. */
  tools: CryptanalysisToolConfig[]
}

const PARAMETER_NAME = /^[A-Za-z_][A-Za-z0-9_]*$/u
const TOOL_NAME = /^[a-z][a-z0-9_]*$/u
const ENV_NAME = /^[A-Za-z_][A-Za-z0-9_]*$/u

const bindingSchema = z.union([
  z.object({
    kind: z.const('option').required(),
    flag: z.string().min(1).required(),
  }),
  z.object({
    kind: z.const('positional').required(),
  }),
]).required()

const parameterSchema = z.object({
  name: z.string().min(1).required(),
  description: z.string().min(1).required(),
  type: z.union(['string', 'integer', 'number', 'boolean'] as const).required(),
  required: z.boolean(),
  binding: bindingSchema,
})

const toolSchema = z.object({
  name: z.string().min(1).required(),
  description: z.string().min(1).required(),
  executable: z.string().min(1).required(),
  baseArgs: z.array(z.string()).required(),
  timeoutMs: z.number().step(1).min(1).max(MAX_TIMER_DELAY_MS).required(),
  terminationGraceMs: z.number().step(1).min(1).max(MAX_TIMER_DELAY_MS).required(),
  maxOutputBytes: z.number().step(1).min(1).max(Number.MAX_SAFE_INTEGER).required(),
  workingDirectory: z.string().min(1).required(),
  permissionMode: z.union(['read-only', 'workspace-write', 'danger-full-access'] as const).required(),
  envAllowlist: z.array(z.string()).required(),
  parameters: z.array(parameterSchema).required(),
})

/** Validated local cryptanalysis adapter configuration. */
export const Config: z<Config> = z.object({
  tools: z.array(toolSchema).min(1).required(),
})

/** A validated tool whose executable and working directory were checked during plugin registration. */
interface PreparedTool extends CryptanalysisToolConfig {
  readonly executablePath: string
  readonly modelParameters: ParameterSchemaSpec
}

const OUTPUT_SCHEMA = {
  type: 'object',
  additionalProperties: false,
  properties: {
    exitCode: { type: 'integer', required: true },
    stdout: { type: 'string', required: true },
    stderr: { type: 'string', required: true },
  },
} as const

const MODE_RANK: Readonly<Record<SandboxMode, number>> = {
  'read-only': 0,
  'workspace-write': 1,
  'danger-full-access': 2,
}

function invalid(field: string, message: string, cause?: unknown): CryptanalysisToolError {
  return new CryptanalysisToolError(
    `tool-cryptanalysis-local: ${field}: ${message}`,
    'CRYPTANALYSIS_INVALID_CONFIG',
    cause === undefined ? undefined : { cause },
  )
}

function validateText(field: string, value: string): void {
  if (value.trim().length === 0) throw invalid(field, 'must not be blank')
  if (value.includes('\0')) throw invalid(field, 'must not contain NUL bytes')
}

function parameterProperty(parameter: CryptanalysisParameterConfig, index: string): ParameterPropertySpec {
  const common = {
    description: parameter.description,
    ...parameter.required === true ? { required: true as const } : {},
  }
  switch (parameter.type) {
    case 'string': return { ...common, type: 'string' }
    case 'integer': return { ...common, type: 'integer' }
    case 'number': return { ...common, type: 'number' }
    case 'boolean': return { ...common, type: 'boolean' }
    default: throw invalid(index, 'has an unsupported type')
  }
}

function modelParameters(tool: CryptanalysisToolConfig, toolIndex: number): ParameterSchemaSpec {
  const properties: Record<string, ParameterPropertySpec> = {}
  for (const [index, parameter] of tool.parameters.entries()) {
    const field = `tools[${toolIndex}].parameters[${index}]`
    validateText(`${field}.name`, parameter.name)
    validateText(`${field}.description`, parameter.description)
    if (!PARAMETER_NAME.test(parameter.name)) {
      throw invalid(`${field}.name`, 'must be a JSON-safe parameter name')
    }
    if (Object.hasOwn(properties, parameter.name)) {
      throw invalid(`${field}.name`, `duplicates parameter "${parameter.name}"`)
    }
    if (parameter.binding.kind === 'option') {
      validateText(`${field}.binding.flag`, parameter.binding.flag)
    }
    properties[parameter.name] = parameterProperty(parameter, field)
  }
  return properties
}

function validateTool(tool: CryptanalysisToolConfig, index: number): ParameterSchemaSpec {
  const field = `tools[${index}]`
  validateText(`${field}.name`, tool.name)
  if (!TOOL_NAME.test(tool.name)) throw invalid(`${field}.name`, 'must match ^[a-z][a-z0-9_]*$')
  validateText(`${field}.description`, tool.description)
  validateText(`${field}.executable`, tool.executable)
  for (const [argIndex, arg] of tool.baseArgs.entries()) {
    if (arg.includes('\0')) throw invalid(`${field}.baseArgs[${argIndex}]`, 'must not contain NUL bytes')
  }
  if (!Number.isSafeInteger(tool.timeoutMs) || tool.timeoutMs < 1 || tool.timeoutMs > MAX_TIMER_DELAY_MS) {
    throw invalid(`${field}.timeoutMs`, 'must be a positive safe integer no greater than the timer limit')
  }
  if (!Number.isSafeInteger(tool.terminationGraceMs) || tool.terminationGraceMs < 1 || tool.terminationGraceMs > MAX_TIMER_DELAY_MS) {
    throw invalid(`${field}.terminationGraceMs`, 'must be a positive safe integer no greater than the timer limit')
  }
  if (!Number.isSafeInteger(tool.maxOutputBytes) || tool.maxOutputBytes < 1) {
    throw invalid(`${field}.maxOutputBytes`, 'must be a positive safe integer')
  }
  validateText(`${field}.workingDirectory`, tool.workingDirectory)
  if (!isAbsolute(tool.workingDirectory)) throw invalid(`${field}.workingDirectory`, 'must be an absolute path')
  const seenEnvironment = new Set<string>()
  for (const [envIndex, envName] of tool.envAllowlist.entries()) {
    if (!ENV_NAME.test(envName)) throw invalid(`${field}.envAllowlist[${envIndex}]`, 'must be an environment variable name')
    if (seenEnvironment.has(envName)) throw invalid(`${field}.envAllowlist[${envIndex}]`, `duplicates environment name "${envName}"`)
    seenEnvironment.add(envName)
  }
  return modelParameters(tool, index)
}

function validateConfig(config: Config): ParameterSchemaSpec[] {
  if (config.tools.length === 0) throw invalid('tools', 'must contain at least one configured tool')
  const names = new Set<string>()
  return config.tools.map((tool, index) => {
    const parameters = validateTool(tool, index)
    if (names.has(tool.name)) throw invalid(`tools[${index}].name`, `duplicates tool name "${tool.name}"`)
    names.add(tool.name)
    return parameters
  })
}

function checkExecutableField(tool: CryptanalysisToolConfig, index: number): void {
  const { executable } = tool
  if (!isAbsolute(executable) && (executable.includes('/') || executable.includes('\\'))) {
    throw invalid(`tools[${index}].executable`, 'must be an absolute path or a bare executable name')
  }
}

function readArguments(args: unknown): Readonly<Record<string, unknown>> {
  if (typeof args !== 'object' || args === null || Array.isArray(args)) {
    throw new ToolArgsError(['arguments must be a JSON object'])
  }
  return args as Readonly<Record<string, unknown>>
}

function modelArgv(tool: PreparedTool, args: unknown): string[] {
  const values = readArguments(args)
  const declared = new Set(tool.parameters.map(parameter => parameter.name))
  const unexpected = Object.keys(values).filter(name => !declared.has(name))
  if (unexpected.length > 0) {
    throw new ToolArgsError(unexpected.map(name => `unexpected argument "${name}"`))
  }
  const argv: string[] = []
  for (const parameter of tool.parameters) {
    const value = values[parameter.name]
    if (value === undefined) {
      if (parameter.required === true) throw new ToolArgsError([`missing required argument "${parameter.name}"`])
      continue
    }
    if (parameter.type === 'boolean' && parameter.binding.kind === 'option') {
      if (value === true) argv.push(parameter.binding.flag)
      continue
    }
    argv.push(...parameter.binding.kind === 'option' ? [parameter.binding.flag] : [], argumentValue(parameter, value))
  }
  return argv
}

function argumentValue(parameter: CryptanalysisParameterConfig, value: unknown): string {
  if (parameter.type === 'string' && typeof value === 'string') return value
  if ((parameter.type === 'integer' || parameter.type === 'number') && typeof value === 'number' && Number.isFinite(value)) {
    return String(value)
  }
  if (parameter.type === 'boolean' && typeof value === 'boolean') return value ? 'true' : 'false'
  throw new ToolArgsError([`argument "${parameter.name}" must be a ${parameter.type}`])
}

function childEnvironment(allowlist: readonly string[]): NodeJS.ProcessEnv {
  const env: NodeJS.ProcessEnv = {}
  for (const name of allowlist) {
    const value = process.env[name]
    if (value !== undefined) env[name] = value
  }
  return env
}

function approvalJustification(tool: CryptanalysisToolConfig): string {
  return `The configured ${tool.name} tool requires ${tool.permissionMode} sandbox access for this call.`
}

function abortOrTimeout(lifecycleSignal: AbortSignal, callerSignal: AbortSignal, timeoutMs: number): void {
  if (timeoutOf(lifecycleSignal, 'CRYPTANALYSIS_TIMEOUT') !== undefined) {
    throw new CryptanalysisToolError(
      `the configured tool exceeded its timeoutMs limit of ${timeoutMs} milliseconds`,
      'CRYPTANALYSIS_TIMEOUT',
    )
  }
  if (callerSignal.aborted) callerSignal.throwIfAborted()
}

function sandboxFailure(
  confined: ConfinedArgv | undefined,
  mode: SandboxMode,
  outcome: SubprocessOutcome,
  stderr: string,
): void {
  if (confined === undefined) return
  const runnerFailure = classifyRunnerFailure(outcome.exitCode, stderr, confined.runnerFailureRules)
  if (runnerFailure !== undefined && mode !== 'danger-full-access') {
    throw new SandboxUnavailableError(mode, runnerFailure.detail)
  }
  if (matchesSignature(outcome.exitCode, stderr, confined.denialSignatures)) {
    throw new CryptanalysisToolError(
      `[sandbox: file access denied under ${mode} mode]`,
      'CRYPTANALYSIS_SANDBOX_DENIED',
    )
  }
}

function failedExit(tool: CryptanalysisToolConfig, outcome: SubprocessOutcome, stdout: string, stderr: string): never {
  if (outcome.exitCode !== null && outcome.exitCode !== 0) {
    const output = [stdout === '' ? '' : `stdout: ${stdout}`, stderr === '' ? '' : `stderr: ${stderr}`]
      .filter(part => part !== '')
      .join('\n')
    throw new CryptanalysisToolError(
      `the configured tool "${tool.name}" exited with code ${outcome.exitCode}${output === '' ? '' : `\n${output}`}`,
      'CRYPTANALYSIS_EXIT_NONZERO',
    )
  }
  throw new CryptanalysisToolError(
    `the configured tool "${tool.name}" terminated from signal ${String(outcome.signal)}`,
    'CRYPTANALYSIS_TERMINATED',
  )
}

async function executeConfiguredTool(
  ctx: Context,
  tool: PreparedTool,
  args: unknown,
  exec: ToolRunContext,
): Promise<{ exitCode: number; stdout: string; stderr: string }> {
  const argv = [tool.executablePath, ...tool.baseArgs, ...modelArgv(tool, args)]
  const standing = ctx.sandboxPolicy.resolve(exec.agent === undefined ? {} : { session: exec.agent.session })
  let mode = tool.permissionMode
  if (MODE_RANK[mode] > MODE_RANK[standing.mode]) {
    mode = await approveEscalation({
      requestedMode: mode,
      justification: approvalJustification(tool),
      effectiveMode: standing.mode,
      subject: 'tool command',
    }, {
      approver: ctx.get('approval'),
      agent: exec.agent,
      callId: exec.callId,
      toolName: tool.name,
      signal: exec.signal,
    })
  }

  const lifecycle = deadline(exec.signal, tool.timeoutMs, 'CRYPTANALYSIS_TIMEOUT')
  let confined: ConfinedArgv | undefined
  try {
    exec.signal.throwIfAborted()
    let spawnArgv = argv
    if (mode !== 'danger-full-access') {
      const sandbox = ctx.get('sandbox')
      if (sandbox === undefined) {
        throw new SandboxUnavailableError(mode, 'the contextual sandbox provider is not composed')
      }
      const policy: SandboxPolicy = { ...standing, mode }
      confined = await sandbox.confine(argv, policy, lifecycle.signal)
      spawnArgv = confined.argv
    }
    const spec: SubprocessSpawnSpec = {
      argv: spawnArgv,
      cwd: tool.workingDirectory,
      stdio: {
        stdin: 'ignore',
        stdout: { maxBytes: tool.maxOutputBytes },
        stderr: { maxBytes: tool.maxOutputBytes },
      },
      graceMs: tool.terminationGraceMs,
      signal: lifecycle.signal,
      env: childEnvironment(tool.envAllowlist),
    }
    const handle = ctx.subprocess.spawn(spec)
    let outcome: SubprocessOutcome
    try {
      outcome = await handle.done
    } finally {
      await handle.waitForExit()
    }
    abortOrTimeout(lifecycle.signal, exec.signal, tool.timeoutMs)
    const stdoutReader = handle.collected.stdout
    const stderrReader = handle.collected.stderr
    if (stdoutReader === undefined || stderrReader === undefined) {
      throw new CryptanalysisToolError(
        'the subprocess provider omitted output streams requested by the adapter',
        'CRYPTANALYSIS_PROCESS_FAILED',
      )
    }
    const stdoutRead = stdoutReader.readFrom(0)
    const stderrRead = stderrReader.readFrom(0)
    if (stdoutRead.lossy) {
      throw new CryptanalysisToolError(
        `stdout exceeded the configured maxOutputBytes limit of ${tool.maxOutputBytes} bytes`,
        'CRYPTANALYSIS_OUTPUT_LIMIT',
      )
    }
    if (stderrRead.lossy) {
      throw new CryptanalysisToolError(
        `stderr exceeded the configured maxOutputBytes limit of ${tool.maxOutputBytes} bytes`,
        'CRYPTANALYSIS_OUTPUT_LIMIT',
      )
    }
    sandboxFailure(confined, mode, outcome, stderrRead.text)
    if (outcome.exitCode !== 0) failedExit(tool, outcome, stdoutRead.text, stderrRead.text)
    return { exitCode: outcome.exitCode, stdout: stdoutRead.text, stderr: stderrRead.text }
  } catch (error) {
    abortOrTimeout(lifecycle.signal, exec.signal, tool.timeoutMs)
    if (confined !== undefined && isRunnerSpawnFailure(error, confined.argv[0], tool.workingDirectory)
      && mode !== 'danger-full-access') {
      throw new SandboxUnavailableError(mode, error instanceof Error ? error.message : String(error))
    }
    throw subprocessSpawnFailure(error, tool.executable)
  } finally {
    lifecycle[Symbol.dispose]()
  }
}

function defineConfiguredTool(ctx: Context, tool: PreparedTool) {
  return defineTool({
    name: tool.name,
    description: tool.description,
    parameters: tool.modelParameters,
    output: {
      schema: OUTPUT_SCHEMA,
      render: (_args, value) => [{ type: 'text', text: JSON.stringify(value) }],
    },
    async execute(args, exec) {
      return await executeConfiguredTool(ctx, tool, args, exec)
    },
  })
}

/**
 * Validate every configured command, resolve its executable, then register all tools. Any invalid field prevents
 * registration, so a partially configured adapter never exposes only part of its command list.
 * @param ctx - Context carrying tool, subprocess, sandbox-policy, and optional approval/sandbox services.
 * @param config - Configuration after schema validation.
 * @returns after every executable and working directory has been checked and every tool registered.
 * @throws {CryptanalysisToolError} When configuration is semantically invalid or an executable/directory is unusable.
 */
export async function apply(ctx: Context, config: Config): Promise<void> {
  const modelSchemas = validateConfig(config)
  const prepared: PreparedTool[] = []
  for (const [index, modelSchema] of modelSchemas.entries()) {
    const tool = config.tools[index]
    if (tool === undefined) throw invalid(`tools[${index}]`, 'is missing during registration')
    checkExecutableField(tool, index)
    let executablePath: string
    try {
      executablePath = await ctx.subprocess.resolveExecutable(tool.executable)
    } catch (error) {
      throw invalid(`tools[${index}].executable`, `cannot resolve ${JSON.stringify(tool.executable)}`, error)
    }
    let directory = false
    try {
      directory = (await stat(tool.workingDirectory)).isDirectory()
    } catch (error) {
      throw invalid(`tools[${index}].workingDirectory`, `${JSON.stringify(tool.workingDirectory)} is not a usable directory`, error)
    }
    if (!directory) {
      throw invalid(`tools[${index}].workingDirectory`, `${JSON.stringify(tool.workingDirectory)} is not a directory`)
    }
    prepared.push({
      ...tool,
      executablePath,
      modelParameters: modelSchema,
    })
  }
  for (const tool of prepared) ctx.tools.register(defineConfiguredTool(ctx, tool))
}
