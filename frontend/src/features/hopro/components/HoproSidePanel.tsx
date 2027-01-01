import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useSnapshot } from 'valtio'
import { Link, useParams } from 'wouter'
import { useConfig } from '@/api/useConfig'
import { hoproApi } from '../api/client'
import { hoproStore } from '../stores/hoproStore'
import { isHoproRecordingEnabled } from '../utils/featureFlags'

const STATUS_LABELS: Record<string, string> = {
  scheduled: 'Đã lên lịch',
  live: 'Đang diễn ra',
  paused: 'Tạm dừng',
  processing: 'Đang xử lý',
  ended: 'Đã kết thúc',
  cancelled: 'Đã hủy',
}

/** Compact HopRo tab embedded inside the original Meet SidePanel. */
export const HoproSidePanel = () => {
  const { roomId } = useParams<{ roomId?: string }>()
  const { currentUser: hoproUser } = useSnapshot(hoproStore)
  const { data: configData } = useConfig()
  const queryClient = useQueryClient()
  const [tab, setTab] = useState<'transcript' | 'conclusions'>('transcript')
  const [actionBusy, setActionBusy] = useState(false)
  const [confirmEnd, setConfirmEnd] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)

  const recordingEnabled = isHoproRecordingEnabled(configData)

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
        Phòng họp thường — không gắn biên bản cuộc họp HopRo.
      </div>
    )
  }

  const canControl =
    hoproUser?.role === 'secretary' || hoproUser?.role === 'chair'
  const meetingSlug = meeting.room_code || roomId || meeting.id
  const segments = transcriptData?.segments ?? []
  const statusLabel = STATUS_LABELS[meeting.status] ?? meeting.status

  const runRecordingAction = async (
    action: 'start' | 'pause' | 'resume' | 'end'
  ) => {
    if (actionBusy) return
    setActionBusy(true)
    setActionError(null)
    try {
      await hoproApi.controlMeetingRecording(meetingSlug, action)
      setConfirmEnd(false)
      await queryClient.invalidateQueries({
        queryKey: ['hopro-room-meeting', roomId],
      })
    } catch (err) {
      setActionError(
        err instanceof Error
          ? err.message
          : 'Không thực hiện được thao tác. Vui lòng thử lại.'
      )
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

      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '8px',
        }}
      >
        <div style={{ fontSize: '0.85rem', color: '#474d5b' }}>
          Trạng thái: <strong>{statusLabel}</strong>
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

      {canControl && !recordingEnabled && (
        <div
          role="note"
          style={{
            padding: '8px 10px',
            borderRadius: '8px',
            background: '#f3f4f6',
            border: '1px solid #d5d9e2',
            color: '#474d5b',
            fontSize: '0.82rem',
          }}
        >
          Tính năng ghi âm và tạo bản chép lời hiện đang tắt theo cấu hình máy
          chủ.
        </div>
      )}

      {canControl && (
        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
          {meeting.status === 'scheduled' && (
            <button
              type="button"
              disabled={actionBusy || !recordingEnabled}
              title={
                recordingEnabled
                  ? 'Bắt đầu ghi âm cuộc họp'
                  : 'Tính năng ghi âm đang tắt trên máy chủ'
              }
              onClick={() => runRecordingAction('start')}
              style={{
                height: '34px',
                padding: '0 12px',
                borderRadius: '8px',
                border: 0,
                background: recordingEnabled ? '#1f7a3f' : '#9aa1ae',
                color: '#fff',
                fontWeight: 600,
                cursor:
                  actionBusy || !recordingEnabled ? 'not-allowed' : 'pointer',
                fontSize: '0.85rem',
                opacity: actionBusy ? 0.7 : 1,
              }}
            >
              {actionBusy ? 'Đang xử lý…' : 'Bắt đầu ghi âm'}
            </button>
          )}
          {meeting.status === 'live' && !confirmEnd && (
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
                  cursor: actionBusy ? 'not-allowed' : 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                {actionBusy ? 'Đang xử lý…' : 'Tạm dừng'}
              </button>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => setConfirmEnd(true)}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#c4273a',
                  color: '#fff',
                  fontWeight: 600,
                  cursor: actionBusy ? 'not-allowed' : 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                Kết thúc &amp; Tạo biên bản
              </button>
            </>
          )}
          {meeting.status === 'paused' && !confirmEnd && (
            <>
              <button
                type="button"
                disabled={actionBusy || !recordingEnabled}
                onClick={() => runRecordingAction('resume')}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: 0,
                  background: recordingEnabled ? '#1f7a3f' : '#9aa1ae',
                  color: '#fff',
                  fontWeight: 600,
                  cursor:
                    actionBusy || !recordingEnabled ? 'not-allowed' : 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                {actionBusy ? 'Đang xử lý…' : 'Tiếp tục ghi'}
              </button>
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => setConfirmEnd(true)}
                style={{
                  height: '34px',
                  padding: '0 12px',
                  borderRadius: '8px',
                  border: 0,
                  background: '#c4273a',
                  color: '#fff',
                  fontWeight: 600,
                  cursor: actionBusy ? 'not-allowed' : 'pointer',
                  fontSize: '0.85rem',
                }}
              >
                Kết thúc
              </button>
            </>
          )}
          {confirmEnd && (
            <div
              role="alertdialog"
              aria-label="Xác nhận kết thúc cuộc họp"
              style={{
                width: '100%',
                padding: '10px',
                borderRadius: '8px',
                background: '#fdedef',
                border: '1px solid #f0b4bb',
                display: 'grid',
                gap: '8px',
              }}
            >
              <div style={{ fontSize: '0.82rem', color: '#8f1b2a', fontWeight: 600 }}>
                Xác nhận kết thúc ghi âm và chuyển sang tạo biên bản cuộc họp?
              </div>
              <div style={{ display: 'flex', gap: '8px' }}>
                <button
                  type="button"
                  disabled={actionBusy}
                  onClick={() => runRecordingAction('end')}
                  style={{
                    height: '32px',
                    padding: '0 12px',
                    borderRadius: '6px',
                    border: 0,
                    background: '#c4273a',
                    color: '#fff',
                    fontWeight: 600,
                    cursor: actionBusy ? 'not-allowed' : 'pointer',
                    fontSize: '0.82rem',
                  }}
                >
                  {actionBusy ? 'Đang kết thúc…' : 'Xác nhận kết thúc'}
                </button>
                <button
                  type="button"
                  disabled={actionBusy}
                  onClick={() => setConfirmEnd(false)}
                  style={{
                    height: '32px',
                    padding: '0 12px',
                    borderRadius: '6px',
                    border: '1px solid #c6cbd5',
                    background: '#fff',
                    color: '#1a1d24',
                    fontWeight: 600,
                    cursor: 'pointer',
                    fontSize: '0.82rem',
                  }}
                >
                  Hủy
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {actionError && (
        <div role="alert" style={{ color: '#c4273a', fontSize: '0.82rem' }}>
          {actionError}
        </div>
      )}

      <div
        role="tablist"
        aria-label="Nội dung cuộc họp HopRo"
        style={{ display: 'flex', borderBottom: '1px solid #e1e4ea', gap: '4px' }}
      >
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'transcript'}
          onClick={() => setTab('transcript')}
          style={{
            padding: '8px 12px',
            border: 0,
            borderBottom:
              tab === 'transcript'
                ? '2px solid #1f7a3f'
                : '2px solid transparent',
            background: 'transparent',
            color: tab === 'transcript' ? '#1f7a3f' : '#474d5b',
            fontWeight: 600,
            cursor: 'pointer',
            fontSize: '0.88rem',
          }}
        >
          Bản chép lời ({segments.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'conclusions'}
          onClick={() => setTab('conclusions')}
          style={{
            padding: '8px 12px',
            border: 0,
            borderBottom:
              tab === 'conclusions'
                ? '2px solid #1f7a3f'
                : '2px solid transparent',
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

      <div
        style={{
          flex: 1,
          overflowY: 'auto',
          display: 'grid',
          gap: '8px',
          alignContent: 'start',
        }}
      >
        {tab === 'transcript' ? (
          segments.length === 0 ? (
            <div style={{ color: '#626977', fontSize: '0.85rem', padding: '12px 0' }}>
              Chưa có bản chép lời nào được ghi nhận.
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
            <Link
              href={`/meetings/${meetingSlug}`}
              style={{ color: '#1f7a3f', fontWeight: 600 }}
            >
              Chi tiết &amp; biên bản
            </Link>
            .
          </div>
        )}
      </div>
    </div>
  )
}
