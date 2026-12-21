import { readFileSync } from 'node:fs'
import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest'
import { runCli } from '../src/cli.ts'
import { LEGACY_CLI_NOTICE, runLegacyCli } from '../src/legacy-bin.ts'

vi.mock('../src/cli.ts', () => ({ runCli: vi.fn() }))

describe('compatibility CLI bin', () => {
  beforeEach(() => { vi.mocked(runCli).mockClear() })

  it('maps the primary and compatibility names to separate executable entries', () => {
    const manifest = JSON.parse(readFileSync(new URL('../package.json', import.meta.url), 'utf8')) as {
      readonly bin: Record<string, string>
    }
    expect(manifest.bin).toEqual({
      'crypto-harness': 'lib/bin.js',
      dsh: 'lib/legacy-bin.js',
    })
  })

  it('writes one migration notice to stderr and forwards options unchanged', async () => {
    const stderr = vi.spyOn(process.stderr, 'write').mockReturnValue(true)
    onTestFinished(() => { stderr.mockRestore() })
    const options = { manageDesktopProfile: true }

    await runLegacyCli(options)

    expect(stderr).toHaveBeenCalledTimes(1)
    expect(stderr).toHaveBeenCalledWith(LEGACY_CLI_NOTICE)
    expect(LEGACY_CLI_NOTICE).toBe(
      'Crypto Harness: this compatibility alias is deprecated; use crypto-harness instead.\n',
    )
    expect(runCli).toHaveBeenCalledTimes(1)
    expect(runCli).toHaveBeenCalledWith(options)
  })

  it('preserves delegated failures after writing the notice', async () => {
    const stderr = vi.spyOn(process.stderr, 'write').mockReturnValue(true)
    onTestFinished(() => { stderr.mockRestore() })
    const failure = new Error('command failed')
    vi.mocked(runCli).mockRejectedValueOnce(failure)

    await expect(runLegacyCli()).rejects.toBe(failure)
    expect(stderr).toHaveBeenCalledWith(LEGACY_CLI_NOTICE)
  })
})
