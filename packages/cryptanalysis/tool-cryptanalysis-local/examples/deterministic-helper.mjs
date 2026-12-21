#!/usr/bin/env node
// Deterministic, offline test/configuration example for tool-cryptanalysis-local.
// It performs no cryptanalysis and makes no network requests.

import { writeFileSync } from 'node:fs'

const [mode, ...args] = process.argv.slice(2)

switch (mode) {
  case 'echo':
    process.stdout.write(`${JSON.stringify(args)}\n`)
    break
  case 'exit':
    process.exit(Number(args[0]))
  case 'sleep':
    writeFileSync(args[0], 'ready\n')
    setTimeout(() => {}, 60_000)
    break
  case 'large':
    process.stdout.write('x'.repeat(Number(args[0])))
    break
  case 'env':
    process.stdout.write(`${JSON.stringify(Object.fromEntries(args.map(name => [name, process.env[name] ?? null])))}\n`)
    break
  default:
    process.stderr.write(`unknown deterministic-helper mode: ${String(mode)}\n`)
    process.exit(2)
}
