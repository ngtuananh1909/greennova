import { useEffect } from 'react'
import { useLocation, useParams } from 'wouter'
import { hoproApi } from '../api/client'

/** Redirect legacy HopRo meeting sub-routes to the simplified slug-based URLs. */
export function HoproLegacyMeetingRedirect({ target }: { target: 'room' | 'detail' }) {
  const { id } = useParams<{ id: string }>()
  const [, navigate] = useLocation()

  useEffect(() => {
    if (!id) {
      navigate('/meetings', { replace: true })
      return
    }
    let cancelled = false
    hoproApi
      .getMeeting(id)
      .then((meeting) => {
        if (cancelled) return
        const slug = meeting.room_code || id
        navigate(target === 'room' ? `/${slug}` : `/meetings/${slug}`, {
          replace: true,
        })
      })
      .catch((err: unknown) => {
        if (import.meta.env.DEV) {
          console.warn('[HoproLegacyMeetingRedirect] Fallback redirect:', err)
        }
        if (!cancelled) navigate('/meetings', { replace: true })
      })
    return () => {
      cancelled = true
    }
  }, [id, target, navigate])

  return (
    <div style={{ padding: '48px 24px', textAlign: 'center', color: '#474d5b' }}>
      Đang chuyển hướng…
    </div>
  )
}

export function HoproLegacyRoomRedirect() {
  return <HoproLegacyMeetingRedirect target="room" />
}

export function HoproLegacyDetailRedirect() {
  return <HoproLegacyMeetingRedirect target="detail" />
}
