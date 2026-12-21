import { defineConfig } from 'tsdown'

/**
 * The Crypto Harness CLI ships its primary and compatibility commands plus the profile lifecycle shared with Desktop.
 * Declarations come from `tsc -b` (dts: false), matching every package.
 */
export default defineConfig({
  entry: {
    bin: 'lib/types/bin.js',
    'legacy-bin': 'lib/types/legacy-bin.js',
    'profile-boot': 'lib/types/profile-boot.js',
  },
  outDir: 'lib',
  format: ['esm'],
  platform: 'node',
  target: 'es2024',
  fixedExtension: false,
  dts: false,
  clean: ['lib/*.js'],
})
