import { useTranslation } from 'react-i18next'
import { RiHand } from '@remixicon/react'
import { ToggleButton } from '@/primitives'
import { css } from '@/styled-system/css'
import { useRoomContext } from '@livekit/components-react'
import { useRaisedHand } from '@/features/rooms/livekit/hooks/useRaisedHand'
import { useRegisterKeyboardShortcut } from '@/features/shortcuts/useRegisterKeyboardShortcut'
import { type ButtonRecipeProps } from '@/primitives/buttonRecipe'
import { ToggleButtonProps } from '@/primitives/ToggleButton'

type Props = Pick<NonNullable<ButtonRecipeProps>, 'variant'> & ToggleButtonProps

export const HandToggle = ({
  variant = 'primaryDark',
  onPress,
  ...props
}: Props) => {
  const { t } = useTranslation('rooms', { keyPrefix: 'controls.hand' })

  const room = useRoomContext()
  const { isHandRaised, isPending, error, toggleRaisedHand } = useRaisedHand({
    participant: room.localParticipant,
  })

  useRegisterKeyboardShortcut({
    id: 'raise-hand',
    handler: toggleRaisedHand,
  })

  const tooltipLabel = isHandRaised ? 'lower' : 'raise'

  return (
    <div
      className={css({
        position: 'relative',
        display: 'inline-block',
      })}
    >
      <ToggleButton
        {...props}
        square
        variant={variant}
        aria-label={t(tooltipLabel)}
        tooltip={error || t(tooltipLabel)}
        isSelected={isHandRaised}
        isDisabled={isPending || props.isDisabled}
        onPress={(e) => {
          void toggleRaisedHand()
          onPress?.(e)
        }}
        data-attr={`controls-hand-${tooltipLabel}`}
      >
        <RiHand />
      </ToggleButton>
      {error && (
        <div
          role="alert"
          style={{
            position: 'absolute',
            bottom: 'calc(100% + 8px)',
            left: '50%',
            transform: 'translateX(-50%)',
            whiteSpace: 'nowrap',
            padding: '6px 10px',
            borderRadius: '8px',
            background: '#a51e2f',
            color: '#fff',
            fontSize: '0.78rem',
            fontWeight: 600,
            zIndex: 50,
            boxShadow: '0 4px 12px rgba(0,0,0,0.2)',
          }}
        >
          {error}
        </div>
      )}
    </div>
  )
}
