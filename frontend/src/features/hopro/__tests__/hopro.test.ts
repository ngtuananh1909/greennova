import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { unwrapPaginated } from '../api/client'
import { buildTranscriptWsUrl } from '../api/useLiveTranscriptWS'
import { MOCK_MEETINGS, MOCK_PENDING_WORDS, MOCK_VOICE_PROFILE } from '../api/mocks'
import { getHomeRouteForRole, hoproStore, setHoproFontScale } from '../stores/hoproStore'

const hoproCss = readFileSync(new URL('../../../styles/hopro.css', import.meta.url), 'utf8')
const fontsCss = readFileSync(new URL('../../../styles/fonts.css', import.meta.url), 'utf8')

describe('HopRo Design System Guardrails', () => {
  it('contains zero #4e61f6 or external Google Fonts CDN URLs in HopRo stylesheets', () => {
    expect(hoproCss).not.toContain('#4e61f6')
    expect(hoproCss).toContain('#1f7a3f')
    expect(hoproCss).toContain('#5b21b6')
    expect(hoproCss).toContain('.hp-drawer')
    expect(hoproCss).toContain('.hp-consent-card')
    expect(hoproCss).toContain('.hp-ts-btn')
    expect(fontsCss).not.toMatch(/https?:\/\/fonts\.googleapis\.com/i)
  })
})

describe('HopRo Stores & Routing Helpers', () => {
  it('maps roles to canonical home routes', () => {
    expect(getHomeRouteForRole('participant')).toBe('/home')
    expect(getHomeRouteForRole('secretary')).toBe('/meetings')
    expect(getHomeRouteForRole('chair')).toBe('/signing')
    expect(getHomeRouteForRole('admin')).toBe('/admin/terms')
  })

  it('updates fontScale in store', () => {
    setHoproFontScale('1.35')
    expect(hoproStore.fontScale).toBe('1.35')
    setHoproFontScale('1.0')
    expect(hoproStore.fontScale).toBe('1.0')
  })

  it('builds live transcript WebSocket URL with optional bearer token', () => {
    expect(buildTranscriptWsUrl('mtg-bsr-001')).toContain(
      '/ws/hopro/meetings/mtg-bsr-001/live/'
    )
    expect(buildTranscriptWsUrl('mtg-bsr-001', 'jwt-abc')).toContain(
      '/ws/hopro/meetings/mtg-bsr-001/live/?token=jwt-abc'
    )
  })

  it('preserves pagination envelope in unwrapPaginated', () => {
    const paginated = unwrapPaginated(
      {
        count: 42,
        next: '/api/v1.0/hopro/meetings/?page=2',
        previous: null,
        results: [{ id: '1' }, { id: '2' }],
      },
      (item) => item.id
    )
    expect(paginated).toEqual({
      count: 42,
      next: '/api/v1.0/hopro/meetings/?page=2',
      previous: null,
      results: ['1', '2'],
    })
  })
})

describe('HopRo Mock Fixtures', () => {
  it('provides mock meetings, pending words, and 13 phonetic groups for explicit mock mode', () => {
    expect(MOCK_MEETINGS.length).toBeGreaterThan(0)
    expect(MOCK_VOICE_PROFILE.groups).toHaveLength(13)
    expect(MOCK_PENDING_WORDS.length).toBeGreaterThan(0)
  })
})
