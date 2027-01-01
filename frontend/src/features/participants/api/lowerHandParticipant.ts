import type { Participant } from 'livekit-client'
import { fetchApi } from '@/api/fetchApi.ts'
import { useRoomData } from '@/features/rooms/livekit/hooks/useRoomData'

export const useLowerHandParticipant = () => {
  const data = useRoomData()

  const lowerHandParticipant = async (participant: Participant) => {
    if (!data?.id) {
      throw new Error('Room id is not available')
    }

    // Send only handRaisedAt: '' so LiveKit preserves all unrelated participant attributes
    return await fetchApi(`rooms/${data.id}/update-participant/`, {
      method: 'POST',
      body: JSON.stringify({
        participant_identity: participant.identity,
        attributes: {
          handRaisedAt: '',
        },
      }),
    })
  }
  return { lowerHandParticipant }
}
