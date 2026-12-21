/** Structured failures reported by configured local cryptanalysis tools. @module */

import { HarnessError } from '@deepseek-ai/dsh-error'

/** Stable failure codes emitted by this package. */
export const CRYPTANALYSIS_TOOL_ERROR_CODES = [
  'CRYPTANALYSIS_INVALID_CONFIG',
  'CRYPTANALYSIS_TIMEOUT',
  'CRYPTANALYSIS_EXIT_NONZERO',
  'CRYPTANALYSIS_OUTPUT_LIMIT',
  'CRYPTANALYSIS_TERMINATED',
  'CRYPTANALYSIS_SANDBOX_DENIED',
  'CRYPTANALYSIS_PROCESS_FAILED',
] as const

/** One machine-routable local cryptanalysis tool failure. */
export type CryptanalysisToolErrorCode = typeof CRYPTANALYSIS_TOOL_ERROR_CODES[number]

/** A configuration or execution failure from a configured local cryptanalysis tool. */
export class CryptanalysisToolError extends HarnessError {
  /** Stable failure class used in tool results and logs. */
  override readonly code: CryptanalysisToolErrorCode

  constructor(message: string, code: CryptanalysisToolErrorCode, options?: ErrorOptions) {
    super(message, code, options)
    this.name = 'CryptanalysisToolError'
    this.code = code
  }
}
