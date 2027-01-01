import { useQuery } from '@tanstack/react-query'
import { RiFileTextLine } from '@remixicon/react'
import { useSnapshot } from 'valtio'
import { useParams } from 'wouter'
import { css } from '@/styled-system/css'
import { ToggleButton } from '@/primitives'
import type { ToggleButtonProps } from '@/primitives/ToggleButton'
import { useSidePanel } from '@/features/rooms/livekit/hooks/useSidePanel'
import { hoproApi } from '../api/client'
import { hoproStore } from '../stores/hoproStore'

/** Toolbar toggle rendered only when the current Meet room is linked to a HopRo meeting. */
export const HoproRoomToggle = ({
  onPress,
  ...props
}: Partial<ToggleButtonProps>) => {
  const { roomId } = useParams<{ roomId?: string }>()
  const { currentUser: hoproUser } = useSnapshot(hoproStore)
  const { isHoproOpen, toggleHopro } = useSidePanel()

  const { data: meeting } = useQuery({
    queryKey: ['hopro-room-meeting', roomId],
    queryFn: () => hoproApi.getMeeting(roomId!),
    enabled: Boolean(roomId && hoproUser),
    retry: false,
    staleTime: 30_000,
  })

  if (!meeting) {
    return null
  }

  return (
    <div
      className={css({
        position: 'relative',
        display: 'inline-block',
      })}
    >
      <ToggleButton
        square
        variant="primaryTextDark"
        aria-label="HopRo"
        tooltip="HopRo · Lời nói & Ghi âm"
        isSelected={isHoproOpen}
        aria-expanded={isHoproOpen}
        onPress={(e) => {
          toggleHopro()
          onPress?.(e)
        }}
        data-attr={`controls-hopro-${isHoproOpen ? 'open' : 'closed'}`}
        {...props}
      >
        <RiFileTextLine />
      </ToggleButton>
    </div>
  )
}
