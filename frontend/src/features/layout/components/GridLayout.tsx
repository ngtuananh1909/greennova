import * as React from 'react'
import type { TrackReferenceOrPlaceholder } from '@livekit/components-core'
import {
  TrackLoop,
  usePagination,
  UseParticipantsOptions,
  useSwipe,
} from '@livekit/components-react'
import { mergeProps } from '@/utils/mergeProps'
import { useGridLayout } from '../hooks/useGridLayout'
import { PaginationControl } from './PaginationControl'
import { useSpeakerPromotionTrigger } from '../hooks/useSpeakerPromotionTrigger'

/** @public */
export interface GridLayoutProps
  extends
    React.HTMLAttributes<HTMLDivElement>,
    Pick<UseParticipantsOptions, 'updateOnlyOn'> {
  children: React.ReactNode
  tracks: TrackReferenceOrPlaceholder[]
}

/**
 * Displays participants in an adaptive rectangular grid where every tile shares
 * equal dimensions and incomplete final rows are horizontally centered.
 *
 * @public
 */
export function GridLayout({ tracks, ...props }: GridLayoutProps) {
  const gridEl = React.useRef<HTMLDivElement>(null)

  const elementProps = React.useMemo(
    () => mergeProps(props, { className: 'lk-grid-layout' }),
    [props]
  )

  const { layout, adaptive } = useGridLayout(gridEl, tracks.length)
  const pagination = usePagination(layout.maxTiles, tracks)
  useSpeakerPromotionTrigger(pagination.tracks, tracks)

  const visibleCount = pagination.tracks.length

  React.useLayoutEffect(() => {
    const container = gridEl.current
    if (!container) return
    const tiles = container.querySelectorAll<HTMLElement>(
      ':scope > .lk-participant-tile'
    )
    tiles.forEach((tile, index) => {
      tile.style.gridColumn = adaptive.getTileGridColumn(index, visibleCount)
    })
  }, [adaptive, visibleCount, pagination.tracks])

  useSwipe(gridEl, {
    onLeftSwipe: pagination.nextPage,
    onRightSwipe: pagination.prevPage,
  })

  return (
    <div
      ref={gridEl}
      data-hp-adaptive-grid="true"
      data-lk-pagination={pagination.totalPageCount > 1}
      {...elementProps}
    >
      <TrackLoop tracks={pagination.tracks}>{props.children}</TrackLoop>
      {tracks.length > layout.maxTiles && (
        <PaginationControl {...pagination} focusShortcut />
      )}
    </div>
  )
}
