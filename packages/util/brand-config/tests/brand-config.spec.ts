import { describe, expect, it } from 'vitest'
import { BRAND, readBrandEnv } from '../src/index.ts'

describe('BRAND', () => {
  it('exposes the Crypto Harness identity and compatibility names', () => {
    expect(BRAND).toEqual({
      displayName: 'Crypto Harness',
      shortName: 'Crypto',
      shortCode: 'CH',
      cliName: 'crypto-harness',
      legacyCliName: 'dsh',
      envPrefix: 'CRYPTO_',
      legacyEnvPrefix: 'DSH_',
      homeDirName: '.crypto-harness',
      legacyHomeDirName: '.dsh',
      workspacePluginDirName: '.crypto-harness-created-plugins',
      legacyWorkspacePluginDirName: '.dsh-created-plugins',
      positioning: 'cryptanalysis (密码分析) agent harness',
      palette: {
        darkBackground: '#181A1C',
        lightBackground: '#F6F8FC',
        primaryBlue: '#7EA0DD',
        lightBlueStart: '#91B2E8',
        lightBlueEnd: '#D3E1FD',
        logoGrayLight: '#B9B9B9',
        logoGrayDark: '#757575',
      },
      assets: {
        mark: 'assets/brand/mark.png',
      },
    })
  })

  it('freezes the top-level value and nested records', () => {
    expect(Object.isFrozen(BRAND)).toBe(true)
    expect(Object.isFrozen(BRAND.palette)).toBe(true)
    expect(Object.isFrozen(BRAND.assets)).toBe(true)
    expect(Reflect.set(BRAND, 'displayName', 'Other')).toBe(false)
    expect(Reflect.set(BRAND.palette, 'primaryBlue', '#000000')).toBe(false)
  })

  it('selects the current environment prefix before its legacy fallback', () => {
    expect(readBrandEnv({ CRYPTO_HOME: '/current', DSH_HOME: '/legacy' }, 'HOME')).toEqual({
      name: 'CRYPTO_HOME',
      value: '/current',
      source: 'current',
    })
  })

  it('falls back to the legacy prefix when the current value is absent or blank', () => {
    expect(readBrandEnv({ DSH_HOME: '/legacy' }, 'HOME')).toEqual({
      name: 'DSH_HOME',
      value: '/legacy',
      source: 'legacy',
    })
    expect(readBrandEnv({ CRYPTO_HOME: '  ', DSH_HOME: '/legacy' }, 'HOME')).toEqual({
      name: 'DSH_HOME',
      value: '/legacy',
      source: 'legacy',
    })
  })

  it('preserves an exact nonblank value and reports no selection for blank inputs', () => {
    expect(readBrandEnv({ CRYPTO_HOME: ' /path with spaces ' }, 'HOME')?.value).toBe(' /path with spaces ')
    expect(readBrandEnv({ CRYPTO_HOME: '', DSH_HOME: '   ' }, 'HOME')).toBeUndefined()
    expect(readBrandEnv({}, 'HOME')).toBeUndefined()
  })
})
