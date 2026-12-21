#!/usr/bin/env node
/**
 * Compatibility command-line entry for the legacy executable alias.
 * @module @deepseek-ai/dsh/legacy-bin
 */

/* v8 ignore file -- built-bin acceptance exercises this self-executing dispatch. */

import { BRAND } from '@deepseek-ai/dsh-brand-config'
import { realpathSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { runCli, type RunCliOptions } from './cli.ts'

/** One-line notice written before the compatibility command delegates to the current CLI. */
export const LEGACY_CLI_NOTICE = `${BRAND.displayName}: this compatibility alias is deprecated; use ${BRAND.cliName} instead.\n`

/**
 * Print the compatibility notice and run the same CLI as the primary executable.
 * @param options - Installation-owned runtime options forwarded unchanged.
 * @returns a promise that settles when the selected command mode finishes.
 */
export async function runLegacyCli(options?: RunCliOptions): Promise<void> {
  process.stderr.write(LEGACY_CLI_NOTICE)
  await runCli(options)
}

if (import.meta.main) {
  // Keep both package bin entries on one canonical module instance under Windows short paths.
  const entry = process.platform === 'win32' ? pathToFileURL(realpathSync.native(import.meta.filename)).href : import.meta.url
  if (entry === import.meta.url) await runLegacyCli()
  else {
    const canonical = await import(entry) as typeof import('./legacy-bin.ts')
    await canonical.runLegacyCli()
  }
}
