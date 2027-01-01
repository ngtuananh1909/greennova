import { Button } from '@/primitives'
import { useTranslation } from 'react-i18next'
import type { Participant } from 'livekit-client'
import { useLowerHandParticipants } from '../api/lowerHandParticipants'
import { css } from '@/styled-system/css'
import { RiHand } from '@remixicon/react'
import { AdminOrOwnerOnly } from '@/features/rooms/components/AdminOrOwnerOnly'

type LowerAllHandsButtonProps = {
  participants: Array<Participant>
}

const LowerAllHandsButtonInner = ({
  participants,
}: LowerAllHandsButtonProps) => {
  const { lowerHandParticipants, isPending, error } = useLowerHandParticipants()
  const { t } = useTranslation('rooms')

  if (!participants.length) return null

  return (
    <div className={css({ marginBottom: '0.5rem' })}>
      <Button
        aria-label={t('participants.lowerParticipantsHand')}
        size="sm"
        fullWidth
        variant="tertiary"
        isDisabled={isPending}
        onPress={() => void lowerHandParticipants()}
        data-attr="participants-lower-hands"
      >
        <RiHand size={16} />
        {isPending ? 'Đang hạ tay…' : t('participants.lowerParticipantsHand')}
      </Button>
      {error && (
        <div
          role="alert"
          style={{
            marginTop: '6px',
            fontSize: '0.8rem',
            color: '#c4273a',
          }}
        >
          {error}
        </div>
      )}
    </div>
  )
}

export const LowerAllHandsButton = ({
  participants,
}: LowerAllHandsButtonProps) => {
  return (
    <AdminOrOwnerOnly>
      <LowerAllHandsButtonInner participants={participants} />
    </AdminOrOwnerOnly>
  )
}
