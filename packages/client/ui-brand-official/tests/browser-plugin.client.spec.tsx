// @vitest-environment jsdom
import { Context } from '@deepseek-ai/cordis'
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SlotRegistry } from '@deepseek-ai/dsh-client-ui-renderer/client'
import { apply, inject } from '../src/client/index.ts'
import { OfficialBrandMark, OfficialBrandName } from '../src/client/Brand.tsx'
import { CryptoHomeMotif } from '../src/client/home-motif/CryptoHomeMotif.tsx'
import { apply as hostApply } from '../src/index.ts'

afterEach(() => {
  cleanup()
  vi.unstubAllEnvs()
  vi.restoreAllMocks()
})

const HOLES = [
  'sidebar.brand.mark',
  'sidebar.brand.name',
  'conversation.hero.brand.mark',
  'conversation.hero.frame',
] as const

async function bench(declare = true) {
  const ctx = new Context()
  await ctx.plugin(SlotRegistry).await()
  const slots = ctx.get('slots') as SlotRegistry
  const declareHoles = () => slots.register({
    name: 'root',
    children: Object.fromEntries(HOLES.map(name => [name, {
      kind: name === 'conversation.hero.frame' ? 'hoc' : 'single',
      scope: 'root',
    }])),
  } as never, () => null)
  const disposeHoles = declare ? declareHoles() : undefined
  return { ctx, slots, declareHoles, disposeHoles }
}

describe('Crypto Harness browser-brand plugin', () => {
  it('keeps the host Loader entry inert', () => {
    expect(hostApply).not.toThrow()
  })

  it('needs only the slot registry and fills every brand showcase in every client build profile', async () => {
    vi.stubEnv('DSH_CLIENT_BUILD_PROFILE', 'local')
    expect(inject).toEqual(['slots'])
    const subject = await bench()
    const fiber = subject.ctx.plugin({ inject: [...inject], apply })
    await fiber.await()
    for (const hole of HOLES) expect(subject.slots.entries(hole)).toHaveLength(1)
    expect(subject.slots.entries('conversation.hero.frame')[0]?.options.id).toBe('crypto-home-motif')
    await fiber.dispose()
    for (const hole of HOLES) expect(subject.slots.entries(hole)).toHaveLength(0)
  })

  it('fills declarations that arrive after activation', async () => {
    const subject = await bench(false)
    await subject.ctx.plugin({ inject: [...inject], apply }).await()
    for (const hole of HOLES) expect(subject.slots.entries(hole)).toHaveLength(0)
    subject.declareHoles()
    await Promise.resolve()
    for (const hole of HOLES) expect(subject.slots.entries(hole)).toHaveLength(1)
  })

  it('renders the supplied ring logo at both requested sidebar sizes and a typographic name', () => {
    const mark = render(<OfficialBrandMark size={34} />)
    const image = mark.container.querySelector('img')
    expect(image?.getAttribute('src')).toContain('crypto-logo')
    const frame = image?.parentElement
    expect(frame?.style.width).toBe('34px')
    expect(frame?.style.height).toBe('34px')
    mark.rerender(<OfficialBrandMark size={24} />)
    const frameAfter = mark.container.querySelector('img')?.parentElement
    expect(frameAfter?.style.width).toBe('24px')
    expect(frameAfter?.style.height).toBe('24px')
    mark.unmount()

    const name = render(<OfficialBrandName />)
    expect(name.getByText('Crypto Harness')).toBeTruthy()
    expect(name.container.querySelector('svg')).toBeNull()
  })

  it('paints only the decorative lattice on the blank home', () => {
    const view = render(<CryptoHomeMotif hero><p>conversation</p></CryptoHomeMotif>)
    expect(view.container.querySelector('[data-crypto-home-motif]')).toBeTruthy()
    expect(view.container.querySelector('[data-crypto-home-motif] img')).toBeNull()
    expect(view.getByText('conversation')).toBeTruthy()
    view.rerender(<CryptoHomeMotif hero={false}><p>conversation</p></CryptoHomeMotif>)
    expect(view.container.querySelector('[data-crypto-home-motif]')).toBeNull()
  })
})
