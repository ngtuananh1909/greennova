import { useState } from 'react'
import { fetchApi } from '@/api/fetchApi'
import { useRoomData } from '@/features/rooms/livekit/hooks/useRoomData'
import { reportError } from '@/features/analytics/telemetry'

export type LowerAllHandsResponse = {
  status: 'success' | 'partial'
  lowered: string[]
  disconnected: string[]
  failed: string[]
}

export const useLowerHandParticipants = () => {
  const data = useRoomData()
  const [isPending, setIsPending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const lowerHandParticipants = async () => {
    if (!data?.id || isPending) return
    setIsPending(true)
    setError(null)
    try {
      const res = await fetchApi<LowerAllHandsResponse>(
        `rooms/${data.id}/lower-all-hands/`,
        { method: 'POST' }
      )
      if (res.status === 'partial' || (res.failed && res.failed.length > 0)) {
        setError(
          `Đã hạ tay ${res.lowered.length} người, nhưng chưa hạ được ${res.failed.length} người. Vui lòng thử lại.`
        )
      }
      return res
    } catch (err) {
      reportError('generic_failure', err, {
        context: 'lower_all_hands',
      })
      setError('Không thể hạ tất cả tay lúc này. Vui lòng thử lại.')
      return undefined
    } finally {
      setIsPending(false)
    }
  }

  return { lowerHandParticipants, isPending, error }
}
