/** Structured failures and stable presentation for the Crypto Harness CLI. */
import { HarnessError } from '@deepseek-ai/dsh-error'

/** Stable failure codes owned by the CLI command layer. */
export const CLI_ERROR_CODES = [
  'CLI_INVALID_ARGUMENT',
  'CLI_PROFILE_NOT_INITIALIZED',
] as const

/** One machine-routable CLI error. */
export type CliErrorCode = typeof CLI_ERROR_CODES[number]

/** A command-line argument or profile precondition rejected before package management. */
export class CliError extends HarnessError {
  override readonly code: CliErrorCode

  constructor(message: string, code: CliErrorCode, options?: ErrorOptions) {
    super(message, code, options)
    this.name = 'CliError'
    this.code = code
  }
}

/**
 * Preserve the CLI's existing `Error: <message>` diagnostics while carrying structured error identity in-process.
 * @param error - thrown command or dependency failure.
 * @returns text written to stderr.
 */
export function cliErrorText(error: unknown): string {
  return error instanceof HarnessError ? `Error: ${error.message}` : String(error)
}
