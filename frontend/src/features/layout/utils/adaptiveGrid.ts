export interface AdaptiveGridOptions {
  /** Whether the layout is in mobile mode (tighter minimum tile width & cap). */
  isMobile?: boolean
  /** Override minimum tile width in pixels. */
  minTileWidth?: number
  /** Override minimum tile height in pixels. */
  minTileHeight?: number
  /** Gap between tiles in pixels used during shape scoring. */
  gap?: number
}

export interface AdaptiveGridResult {
  /** Number of logical columns in the grid. */
  cols: number
  /** Number of visual rows (`Math.ceil(visibleCount / cols)`). */
  rows: number
  /** Maximum tiles that fit on one page before pagination kicks in. */
  maxTiles: number
  /** Number of CSS grid sub-columns (`cols * 2`) used to center a partial last row. */
  subColumns: number
  /** Returns the CSS `grid-column` value for a tile at `index` among `visibleCount` tiles. */
  getTileGridColumn: (index: number, visibleCount: number) => string
}

const TARGET_ASPECT = 16 / 9
const DESKTOP_MIN_TILE_WIDTH = 220
const MOBILE_MIN_TILE_WIDTH = 145
const MIN_TILE_HEIGHT = 140
const DEFAULT_GAP = 16
const MOBILE_GAP = 8
const MAX_DESKTOP_TILES = 16
const MAX_MOBILE_TILES = 4
const MOBILE_BREAKPOINT_PX = 600
const FORCE_TWO_COLS_COUNT = 4

/**
 * Computes the CSS `grid-column` value for a tile within a `cols * 2` sub-column
 * grid so every tile has identical width and any partial last row is horizontally
 * centered.
 */
export function getCenteredTileGridColumn(
  index: number,
  visibleCount: number,
  cols: number
): string {
  if (cols <= 1 || visibleCount <= 0) {
    return 'span 2'
  }
  const rows = Math.ceil(visibleCount / cols)
  const tilesInLastRow = visibleCount - cols * (rows - 1)
  const hasPartialLastRow = tilesInLastRow > 0 && tilesInLastRow < cols
  if (!hasPartialLastRow) {
    return 'span 2'
  }
  const row = Math.floor(index / cols)
  const colIndex = index % cols
  if (row === rows - 1 && colIndex === 0) {
    const offset = cols - tilesInLastRow
    return `${offset + 1} / span 2`
  }
  return 'span 2'
}

/**
 * Evaluates all feasible rectangular `(cols, rows)` shapes inside
 * `(stageWidth, stageHeight)` and picks the one maximizing rendered 16:9 tile
 * area while eliminating empty trailing rows (`rows = Math.ceil(visibleCount / cols)`).
 *
 * Uses `subColumns = cols * 2` so partial last rows are horizontally centered
 * with equal tile widths across every row.
 */
export function computeAdaptiveGrid(
  count: number,
  stageWidth: number,
  stageHeight: number,
  isMobileOrOptions?: boolean | AdaptiveGridOptions
): AdaptiveGridResult {
  const options: AdaptiveGridOptions =
    typeof isMobileOrOptions === 'boolean'
      ? { isMobile: isMobileOrOptions }
      : (isMobileOrOptions ?? {})

  const safeWidth = Number.isFinite(stageWidth) && stageWidth > 0 ? stageWidth : 0
  const safeHeight =
    Number.isFinite(stageHeight) && stageHeight > 0 ? stageHeight : 0

  const isMobile =
    options.isMobile ?? (safeWidth > 0 && safeWidth < MOBILE_BREAKPOINT_PX)
  const minTileWidth =
    options.minTileWidth ??
    (isMobile ? MOBILE_MIN_TILE_WIDTH : DESKTOP_MIN_TILE_WIDTH)
  const minTileHeight = options.minTileHeight ?? MIN_TILE_HEIGHT
  const gap = options.gap ?? (isMobile ? MOBILE_GAP : DEFAULT_GAP)

  if (count <= 0) {
    return {
      cols: 1,
      rows: 1,
      maxTiles: isMobile ? MAX_MOBILE_TILES : MAX_DESKTOP_TILES,
      subColumns: 2,
      getTileGridColumn: () => 'span 2',
    }
  }

  // Fallback before container measurement completes (width/height = 0).
  if (safeWidth === 0 || safeHeight === 0) {
    const maxTiles = isMobile ? MAX_MOBILE_TILES : Math.min(count, 9)
    const visibleCount = Math.min(count, Math.max(1, maxTiles))
    const cols = Math.min(
      visibleCount,
      Math.max(1, Math.ceil(Math.sqrt(visibleCount)))
    )
    const rows = Math.ceil(visibleCount / cols)
    return {
      cols,
      rows,
      maxTiles: Math.max(1, maxTiles),
      subColumns: cols * 2,
      getTileGridColumn: (index, visible) =>
        getCenteredTileGridColumn(index, visible, cols),
    }
  }

  const maxFeasibleCols = Math.max(
    1,
    Math.floor((safeWidth + gap) / (minTileWidth + gap))
  )
  const maxFeasibleRows = Math.max(
    1,
    Math.floor((safeHeight + gap) / (minTileHeight + gap))
  )

  const maxCapacity = isMobile ? MAX_MOBILE_TILES : MAX_DESKTOP_TILES
  const maxTiles = Math.max(
    1,
    Math.min(maxCapacity, maxFeasibleCols * maxFeasibleRows)
  )

  const visibleCount = Math.min(count, maxTiles)

  if (visibleCount === 1) {
    return {
      cols: 1,
      rows: 1,
      maxTiles,
      subColumns: 2,
      getTileGridColumn: () => 'span 2',
    }
  }

  const minCols =
    visibleCount >= FORCE_TWO_COLS_COUNT && maxFeasibleCols >= 2 ? 2 : 1
  const upperCols = Math.min(visibleCount, maxFeasibleCols)

  let bestCols = minCols
  let bestRows = Math.ceil(visibleCount / minCols)
  let bestScore = -Infinity

  for (let cols = minCols; cols <= upperCols; cols++) {
    const rows = Math.ceil(visibleCount / cols)
    if (rows > maxFeasibleRows) continue

    const cellW = (safeWidth - gap * (cols - 1)) / cols
    const cellH = (safeHeight - gap * (rows - 1)) / rows
    if (cellW <= 0 || cellH <= 0) continue

    // Rendered 16:9 area that fits inside this cell without cropping.
    const renderedW = Math.min(cellW, cellH * TARGET_ASPECT)
    const renderedH = renderedW / TARGET_ASPECT
    const renderedArea = renderedW * renderedH

    // Prefer maximum rendered 16:9 area; break ties toward fewer empty cells and fewer rows.
    const emptyCells = cols * rows - visibleCount
    const score = renderedArea - emptyCells * 1 - rows * 0.1

    if (score > bestScore) {
      bestScore = score
      bestCols = cols
      bestRows = rows
    }
  }

  const subColumns = bestCols * 2

  return {
    cols: bestCols,
    rows: bestRows,
    maxTiles,
    subColumns,
    getTileGridColumn: (index, visible) =>
      getCenteredTileGridColumn(index, visible, bestCols),
  }
}
