import { describe, expect, it } from 'vitest'
import { computeAdaptiveGrid, getCenteredTileGridColumn } from './adaptiveGrid'

describe('computeAdaptiveGrid', () => {
  it('handles 1 through 9 participants on desktop 1366x768 with no empty trailing rows', () => {
    const stageW = 1318
    const stageH = 660
    for (let count = 1; count <= 9; count++) {
      const res = computeAdaptiveGrid(count, stageW, stageH)
      const visible = Math.min(count, res.maxTiles)
      expect(res.rows).toBe(Math.ceil(visible / res.cols))
      expect(res.subColumns).toBe(res.cols * 2)
      expect(res.cols * res.rows).toBeGreaterThanOrEqual(visible)
      expect(res.cols * (res.rows - 1)).toBeLessThan(visible)
    }
  })

  it('centers partial final rows for odd counts (3, 5, 7) on 1920x1080 and 1366x768', () => {
    // 3 participants on desktop: 2x2 or 3x1 depending on area; if 2x2, tile 2 centers at 2 / span 2
    const g3 = computeAdaptiveGrid(3, 1318, 660)
    if (g3.cols === 2 && g3.rows === 2) {
      expect(g3.getTileGridColumn(0, 3)).toBe('span 2')
      expect(g3.getTileGridColumn(1, 3)).toBe('span 2')
      expect(g3.getTileGridColumn(2, 3)).toBe('2 / span 2')
    } else {
      expect(g3.cols).toBe(3)
      expect(g3.rows).toBe(1)
    }

    // 5 participants on 1920x1080 -> 3x2, last row has 2 tiles centered (offset = 3 - 2 = 1 -> 2 / span 2)
    const g5 = computeAdaptiveGrid(5, 1872, 960)
    expect(g5.cols).toBe(3)
    expect(g5.rows).toBe(2)
    expect(g5.getTileGridColumn(3, 5)).toBe('2 / span 2')
    expect(g5.getTileGridColumn(4, 5)).toBe('span 2')

    // 7 participants on 1920x1080 -> 3x3 (last row 1 tile centered at 3 / span 2) or 4x2 (last row 3 tiles centered at 2 / span 2)
    const g7 = computeAdaptiveGrid(7, 1872, 960)
    const lastRowStart = g7.cols * (g7.rows - 1)
    const expectedOffset = g7.cols - (7 - lastRowStart)
    if (expectedOffset > 0) {
      expect(g7.getTileGridColumn(lastRowStart, 7)).toBe(
        `${expectedOffset + 1} / span 2`
      )
    }
  })

  it('recalculates sensibly across portrait and mobile viewports (375x812, 390x844, 768x1024)', () => {
    const viewports: Array<[string, number, number]> = [
      ['mobile-375x812', 359, 680],
      ['mobile-390x844', 374, 710],
      ['tablet-768x1024', 736, 900],
      ['desktop-with-sidepanel', 960, 660],
    ]
    for (const [, w, h] of viewports) {
      for (const count of [1, 2, 3, 4, 5, 6, 7, 8, 9, 12]) {
        const res = computeAdaptiveGrid(count, w, h)
        expect(res.cols).toBeGreaterThanOrEqual(1)
        expect(res.rows).toBeGreaterThanOrEqual(1)
        expect(res.maxTiles).toBeGreaterThanOrEqual(1)
        const visible = Math.min(count, res.maxTiles)
        expect(res.rows).toBe(Math.ceil(visible / res.cols))
      }
    }
  })

  it('caps mobile viewports to at most 4 tiles per page for pagination', () => {
    const mobile = computeAdaptiveGrid(9, 359, 680)
    expect(mobile.maxTiles).toBeLessThanOrEqual(4)
  })

  it('handles zero or unmeasured stage dimensions safely without NaN', () => {
    const unmeasured = computeAdaptiveGrid(5, 0, 0)
    expect(unmeasured.cols).toBeGreaterThanOrEqual(1)
    expect(unmeasured.rows).toBeGreaterThanOrEqual(1)
    expect(getCenteredTileGridColumn(0, 0, 2)).toBe('span 2')
  })
})
