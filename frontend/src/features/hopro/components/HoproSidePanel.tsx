import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSnapshot } from 'valtio'
import { Link, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import { hoproStore } from '../stores/hoproStore'

/** Compact HopRo tab embedded inside the original Meet SidePanel. */
export const HoproSidePanel = () => {
  const { roomId } = useParams<{ roomId?: string }>()
  const { currentUser: hoproUser } = useSnapshot(hoproStore)
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<'transcript' | 'conclusions'>('transcript')
  const [actionBusy, setActionBusy] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const { data: meeting } = useQuery({
    queryKey: ['hopro-room-meeting', roomId],
    queryFn: () => hoproApi.getMeeting(roomId!),
    enabled: Boolean(roomId && hoproUser),
    retry: false,
    staleTime: 30_000,
  })

  const { data: transcriptData } = useQuery({
    queryKey: ['hopro-room-transcript', roomId],
    queryFn: () => hoproApi.getMeetingTranscript(roomId!),
    enabled: Boolean(roomId && meeting),
    refetchInterval: meeting?.status === 'live' ? 5000 : false,
    retry: false,
  })

  if (!meeting) {
    return (
      <div style={{ padding: '16px 24px', color: '#626977', fontSize: '0.9rem' }}>
        Phòng Meet thường — không gắn biên bản HopRo.
      </div>
    )
  }

  const canControl =
    hoproUser?.role === 'secretary' || hoproUser?.role === 'chair'
  const meetingSlug = meeting.room_code || roomId || meeting.id
  const segments = transcriptData?.segments ?? []

  const runRecordingAction = async (action: 'start' | 'pause' | 'resume' | 'end') => {
    setActionBusy(true)
    setActionError(null)
    try {
      await hoproApi.controlMeetingRecording(meetingSlug, action)
      await queryClient.invalidateQueries({ queryKey: ['hopro-room-meeting', roomId] })
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Không thực hiện được thao tác.')
    } finally {
      setActionBusy(false)
    }
  }

  return (
    <div
      style={{
        display: 'flex',
        flexDirection: 'column',
        flex: 1,
        overflow: 'hidden',
        padding: '12px 16px 16px',
        gap: '12px',
      }}
    >
      {meeting.status === 'live' && (
        <div
          role="status"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            padding: '8px 12px',
            borderRadius: '8px',
            background: '#fdedef',
            color: '#c4273a',
            fontWeight: 600,
            fontSize: '0.85rem',
          }}
        >
          <span
            aria-hidden="true"
            style={{
              width: '8px',
              height: '8px',
              borderRadius: '50%',
              background: '#c4273a',
            }}
          />
          Đang ghi âm cuộc họp
        </div>
      )}

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
        <div style={{ fontSize: '0.85rem', color: '#474d5b' }}>
          Trạng thái: <strong>{meeting.status}</strong>
        </div>
        <Link
          href={`/meetings/${meetingSlug}`}
          style={{
            fontSize: '0.82rem',
            fontWeight: 600,
            color: '#1f7a3f',
            textDecoration: 'underline',
          }}
        >
          Chi tiết &amp; biên bản
        </Link>
      </div>

      {canControl && (
        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
          {meeting.status === 'scheduled' && (
            <button
              type="button"
              disabled={actionBusy}
              onClick={() => runRecordingAction('start')}
              style={{
                height: '34px',
                padding: '0 12px',
                borderRadius: '8px',
                border: 0,
                background: '#1f7a3f',
                color: '#fff',
                fontWeight: 600,
                cursor: 'pointer',
                fontSize: '0.85rem',
              }}
            >
              Bắt đầu ghi âm
            </button>
          )}
          {meeting.status === 'live' && (
            <>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => runRecordingAction('pause')}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: '1px solid #c6cbd5',
                  background: '#fff',
                  fontWeight: 600,
                  cursor: 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                Tạm dừng
              </button>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => runRecordingAction('end')}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#c4273a',
                  color: '#fff',
                  fontWeight: 600,
                  cursor: 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                Kết thúc &amp; Tạo biên bản
              </button>
            </>
          )}
          {meeting.status === 'paused' && (
            <>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => runRecordingAction('resume')}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#1f7a3f',
                  color: '#fff',
                  fontWeight: 600,
                  cursor: 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                Tiếp tục ghi
              </button>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => runRecordingAction('end')}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#c4273a',
                  color: '#fff',
                  fontWeight: 600,
                  cursor: 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                Kết thúc
              </button>
            </>
          )}
        </div>
      )}

      {actionError && (
        <div role="alert" style={{ color: '#c4273a', fontSize: '0.82rem' }}>
          {actionError}
        </div>
      )}

      <div style={{ display: 'flex', borderBottom: '1px solid #e1e4ea', gap: '4px' }}>
        <button
          type="button"
          onClick={() => setTab('transcript')}
          style={{
            padding: '8px 12px',
            border: 0,
            borderBottom: tab === 'transcript' ? '2px solid #1f7a3f' : '2px solid transparent',
            background: 'transparent',
            color: tab === 'transcript' ? '#1f7a3f' : '#474d5b',
            fontWeight: 600,
            cursor: 'pointer',
            fontSize: '0.88rem',
          }}
        >
          Lời nói ({segments.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('conclusions')}
          style={{
            padding: '8px 12px',
            border: 0,
            borderBottom: tab === 'conclusions' ? '2px solid #1f7a3f' : '2px solid transparent',
            background: 'transparent',
            color: tab === 'conclusions' ? '#1f7a3f' : '#474d5b',
            fontWeight: 600,
            cursor: 'pointer',
            fontSize: '0.88rem',
          }}
        >
          Kết luận
        </button>
      </div>

      <div style={{ flex: 1, overflowY: 'auto', display: 'grid', gap: '8px', alignContent: 'start' }}>
        {tab === 'transcript' ? (
          segments.length === 0 ? (
            <div style={{ color: '#626977', fontSize: '0.85rem', padding: '12px 0' }}>
              Chưa có lời nói nào được ghi nhận.
            </div>
          ) : (
            segments.map((seg) => (
              <div
                key={seg.id}
                style={{
                  padding: '8px 10px',
                  borderRadius: '8px',
                  background: '#f8f9fb',
                  border: '1px solid #e1e4ea',
                  fontSize: '0.85rem',
                }}
              >
                <div style={{ fontWeight: 600, color: '#1a1d24', marginBottom: '2px' }}>
                  {seg.speaker_name}
                </div>
                <div style={{ color: '#333945' }}>{seg.final_text || seg.raw_text}</div>
              </div>
            ))
          )
        ) : (
          <div style={{ color: '#626977', fontSize: '0.85rem', padding: '12px 0' }}>
            Xem và chỉnh sửa các kết luận chính thức trong trang{' '}
            <Link href={`/meetings/${meetingSlug}`} style={{ color: '#1f7a3f', fontWeight: 600 }}>
              Chi tiết &amp; biên bản
            </Link>
            .
          </div>
        )}
      </div>
    </div>
  )
}
