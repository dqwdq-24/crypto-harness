/** Keyless real-profile checks for the default Crypto Harness shell and home showcase. */
import { mkdir, mkdtemp } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium, type Browser, type Page } from 'playwright'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { launchWebScaffold, watchConsole, type WebScaffold } from './scaffold.ts'
import { ZH_BROWSER_LOCALE } from './support.ts'

const artifacts = fileURLToPath(new URL('../../../.artifacts/home-motif/', import.meta.url))

describe('Crypto Harness shell and home motif in the default Web profile', () => {
  let scaffold: WebScaffold
  let browser: Browser
  let page: Page
  let consoleState: ReturnType<typeof watchConsole>
  let captureDir: string

  beforeAll(async () => {
    await mkdir(artifacts, { recursive: true })
    captureDir = await mkdtemp(join(artifacts, 'run-'))
    scaffold = await launchWebScaffold({ firstUse: true })
    browser = await chromium.launch(process.env.DSH_PLAYWRIGHT_EXECUTABLE_PATH === undefined
      ? undefined
      : { executablePath: process.env.DSH_PLAYWRIGHT_EXECUTABLE_PATH })
    page = await browser.newPage({ viewport: { width: 1440, height: 960 }, locale: ZH_BROWSER_LOCALE })
    consoleState = watchConsole(page)
    await page.goto(scaffold.authenticatedUrl)
    await page.locator('[data-crypto-home-motif]').waitFor()
    await page.locator('[data-composer-input]').waitFor()
  }, 120_000)

  afterAll(async () => {
    try {
      await browser?.close()
    } finally {
      await scaffold?.close()
    }
  })

  it('renders the Crypto Harness mark and name in the default sidebar', async () => {
    expect(await page.locator('[data-slot="sidebar.brand.mark"] img').getAttribute('src')).toContain('crypto-logo')
    expect(await page.locator('[data-slot="sidebar.brand.name"]').innerText()).toBe('Crypto Harness')
    expect(await page.locator('[data-slot="sidebar.brand.mark"] svg').count()).toBe(0)
    expect(await page.title()).toBe('Crypto Harness')
  })

  it('uses the supplied ring logo and keeps the home motif image-free', async () => {
    const heroMark = page.locator('[data-slot="conversation.hero.brand.mark"] img')
    const motif = page.locator('[data-crypto-home-motif]')
    expect(await heroMark.count()).toBe(1)
    expect(await heroMark.getAttribute('src')).toContain('crypto-logo')
    expect(await motif.getAttribute('aria-hidden')).toBe('true')
    expect(await motif.evaluate(node => getComputedStyle(node).pointerEvents)).toBe('none')
    expect(await motif.locator('img').count()).toBe(0)
  })

  it('keeps the decorative motif between the Conversation background and its content', async () => {
    const order = await page.locator('[data-crypto-home-motif]').evaluate((node) => {
      const stacking = (element: Element): boolean => {
        const style = getComputedStyle(element)
        return style.isolation === 'isolate' || (style.zIndex !== 'auto' && style.position !== 'static')
          || style.transform !== 'none' || style.opacity !== '1' || style.filter !== 'none'
      }
      let context: Element | null = node.parentElement
      while (context !== null && context !== document.documentElement && !stacking(context)) context = context.parentElement
      if (context === null || context === document.documentElement) return { found: false }
      return {
        found: true,
        zIndex: getComputedStyle(node).zIndex,
        phase: context.getAttribute('data-phase'),
        isolation: getComputedStyle(context).isolation,
        paintsBackground: getComputedStyle(context).backgroundColor !== 'rgba(0, 0, 0, 0)',
      }
    })
    expect(order).toEqual({
      found: true, zIndex: '-1', phase: 'hero', isolation: 'isolate', paintsBackground: true,
    })
  })

  it('keeps the blank-home backdrop responsive in both themes', async () => {
    const settings = scaffold.ctx.get('settings')!
    const motif = page.locator('[data-crypto-home-motif]')
    await settings.update('ui-theme', { preference: 'light' })
    await expect.poll(() => page.locator('body').getAttribute('data-ds-dark-theme')).toBeNull()
    expect(await motif.locator('img').count()).toBe(0)
    await page.screenshot({ path: `${captureDir}/light.png` })
    await settings.update('ui-theme', { preference: 'dark' })
    await expect.poll(() => page.locator('body').getAttribute('data-ds-dark-theme')).toBe('')
    expect(await motif.locator('img').count()).toBe(0)
    await page.screenshot({ path: `${captureDir}/dark.png` })
    try {
      await page.setViewportSize({ width: 390, height: 844 })
      await page.keyboard.press('Escape')
      await page.waitForTimeout(350)
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
      await page.screenshot({ path: `${captureDir}/narrow.png` })
    } finally {
      await page.setViewportSize({ width: 1440, height: 960 })
      await settings.update('ui-theme', { preference: 'light' })
    }
    expect(consoleState.pageErrors).toEqual([])
    expect(consoleState.warnings).toEqual([])
  })
})
