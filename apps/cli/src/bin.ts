#!/usr/bin/env node
/**
 * Primary command-line entry for Crypto Harness.
 * @module @deepseek-ai/dsh/bin
 */

/* v8 ignore file -- built-bin acceptance exercises this self-executing dispatch. */

import { realpathSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import { runCli } from './cli.ts'

export { runCli, type RunCliOptions } from './cli.ts'

if (import.meta.main) {
  // Windows ESM can retain an 8.3 spelling while profile resolution expands it.
  const entry = process.platform === 'win32' ? pathToFileURL(realpathSync.native(import.meta.filename)).href : import.meta.url
  if (entry === import.meta.url) await runCli()
  else {
    const canonical = await import(entry) as typeof import('./bin.ts')
    await canonical.runCli()
  }
}
