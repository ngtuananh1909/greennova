import type {
  GridLayoutDefinition,
  GridLayoutInfo,
} from '@livekit/components-core'
import * as React from 'react'
import { useSize } from '@/features/rooms/livekit/hooks/useResizeObserver'
import {
  computeAdaptiveGrid,
  type AdaptiveGridResult,
} from '../utils/adaptiveGrid'

/**
 * Computes an adaptive rectangular meeting grid using available stage dimensions,
 * eliminating empty trailing rows and exposing `cols * 2` CSS sub-columns so
 * incomplete final rows (such as 3, 5, or 7 participants) are centered with
 * identical tile widths.
 *
 * @public
 */
export function useGridLayout(
  /** HTML element that contains the grid. */
  gridElement: React.RefObject<HTMLDivElement>,
  /** Count of tracks that should get laid out */
  trackCount: number,
  _options: {
    gridLayouts?: GridLayoutDefinition[]
  } = {}
): {
  layout: GridLayoutInfo
  adaptive: AdaptiveGridResult
  containerWidth: number
  containerHeight: number
} {
  const { width, height } = useSize(gridElement)

  const adaptive = React.useMemo(
    () => computeAdaptiveGrid(trackCount, width, height),
    [trackCount, width, height]
  )

  const layout = React.useMemo<GridLayoutInfo>(
    () => ({
      name: `${adaptive.cols}x${adaptive.rows}`,
      columns: adaptive.cols,
      rows: adaptive.rows,
      maxTiles: adaptive.maxTiles,
      minWidth: 0,
      minHeight: 0,
    }),
    [adaptive.cols, adaptive.rows, adaptive.maxTiles]
  )

  React.useLayoutEffect(() => {
    if (gridElement.current) {
      gridElement.current.style.setProperty(
        '--lk-col-count',
        adaptive.subColumns.toString()
      )
      gridElement.current.style.setProperty(
        '--lk-row-count',
        adaptive.rows.toString()
      )
      gridElement.current.style.setProperty(
        '--hp-logical-cols',
        adaptive.cols.toString()
      )
    }
  }, [gridElement, adaptive.subColumns, adaptive.rows, adaptive.cols])

  return {
    layout,
    adaptive,
    containerWidth: width,
    containerHeight: height,
  }
}
