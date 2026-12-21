/** Structured failures reported by the one-shot headless runner. */
import { HarnessError } from '@deepseek-ai/dsh-error'

/** Stable failure codes owned by the headless runner. */
export const HEADLESS_ERROR_CODES = [
  'HEADLESS_INVALID_ARGUMENT',
  'HEADLESS_SERVICE_UNAVAILABLE',
  'HEADLESS_PROFILE_CONFIGURATION_INVALID',
  'HEADLESS_SESSION_NOT_FOUND',
  'HEADLESS_SESSION_UNSUPPORTED',
  'HEADLESS_SESSION_UNAVAILABLE',
  'HEADLESS_SESSION_CORRUPT',
] as const

/** One machine-routable headless-runner failure. */
export type HeadlessErrorCode = typeof HEADLESS_ERROR_CODES[number]

/** A headless run rejected before it can drive a Session. */
export class HeadlessError extends HarnessError {
  override readonly code: HeadlessErrorCode

  constructor(message: string, code: HeadlessErrorCode, options?: ErrorOptions) {
    super(message, code, options)
    this.name = 'HeadlessError'
    this.code = code
  }
}
