/** Structured failures raised while resolving profiles and plugin compatibility. */
import { HarnessError } from '@deepseek-ai/dsh-error'

/** Stable failure codes owned by application boot. */
export const APP_BOOT_ERROR_CODES = [
  'APP_BOOT_INVALID_BUNDLE_PLATFORM',
  'APP_BOOT_UNSUPPORTED_PLATFORM',
  'APP_BOOT_INVALID_RUNTIME_VERSION',
  'APP_BOOT_INVALID_PLUGIN_MANIFEST',
  'APP_BOOT_INVALID_VERSION_EXEMPTION',
  'APP_BOOT_VERSION_EXEMPTION_CONSENT_REQUIRED',
  'APP_BOOT_VERSION_EXEMPTION_RUNTIME_MISMATCH',
  'APP_BOOT_COMPATIBILITY_FILE_CORRUPT',
  'APP_BOOT_INVALID_PROFILE_NAME',
  'APP_BOOT_BUNDLE_NOT_FOUND',
  'APP_BOOT_INVALID_BUNDLE',
  'APP_BOOT_INCOMPATIBLE_BUNDLE',
  'APP_BOOT_PROFILE_NOT_FOUND',
] as const

/** One machine-routable application-boot failure. */
export type AppBootErrorCode = typeof APP_BOOT_ERROR_CODES[number]

/** A profile, bundle, or compatibility value rejected before application launch. */
export class AppBootError extends HarnessError {
  override readonly code: AppBootErrorCode

  constructor(message: string, code: AppBootErrorCode, options?: ErrorOptions) {
    super(message, code, options)
    this.name = 'AppBootError'
    this.code = code
  }
}
