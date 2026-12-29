import { useEffect, useState } from 'react'
import { useLocation, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MeetingDetail } from '../api/types'
import { useLiveTranscriptWS } from '../api/useLiveTranscriptWS'
import { HoproShell } from '../components/HoproShell'
import { RoleGuard } from '../components/RoleGuard'
import { WordProvenancePopover } from '../components/WordProvenancePopover'

function SecretaryConsoleContent() {
  const { id } = useParams<{ id: string }>()
  const [, navigate] = useLocation()
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const { lines, appendLocalConclusion, connectionState } = useLiveTranscriptWS(id ?? '')
  const [recState, setRecState] = useState<'ready' | 'live' | 'paused'>('ready')
  const [busy, setBusy] = useState(false)
  const [uncertainOnly, setUncertainOnly] = useState(false)
  const [endConfirm, setEndConfirm] = useState(false)
  const [assignee, setAssignee] = useState('')
  const [dueDate, setDueDate] = useState(() => {
    const d = new Date()
    d.setDate(d.getDate() + 3)
    return d.toISOString().slice(0, 10)
  })

  useEffect(() => {
    if (!id) return
    hoproApi
      .getMeeting(id)
      .then((detail) => {
        setMeeting(detail)
        if (detail.status === 'live') setRecState('live')
        else if (detail.status === 'paused') setRecState('paused')
        if (detail.participants.length > 0) {
          setAssignee(detail.participants[0].full_name)
        }
      })
      .catch((err: unknown) => {
        setLoadError(err instanceof Error ? err.message : 'Không thể tải thông tin cuộc họp.')
      })
  }, [id])

  const displayedLines = uncertainOnly
    ? lines.filter((l) => l.spans.some((s) => s.kind === 'nghi' || s.kind === 'llm'))
    : lines

  const disconnected = (meeting?.participants ?? []).filter(
    (p) => p.connection_status === 'disconnected'
  )

  const handleRecordingAction = async (action: 'start' | 'pause' | 'resume' | 'end') => {
    if (!id) return
    setBusy(true)
    setActionError(null)
    try {
      await hoproApi.controlMeetingRecording(id, action)
      if (action === 'start' || action === 'resume') setRecState('live')
      else if (action === 'pause') setRecState('paused')
      else navigate(`/meetings/${id}/processing`)
    } catch (err: unknown) {
      setActionError(err instanceof Error ? err.message : 'Không thể cập nhật trạng thái ghi âm.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <HoproShell
      title={meeting ? `Điều khiển: ${meeting.title}` : 'Bảng điều khiển Thư ký'}
      actions={
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {recState !== 'live' ? (
            <button
              type="button"
              disabled={busy}
              className="hp-btn hp-btn-primary"
              onClick={() => handleRecordingAction(recState === 'paused' ? 'resume' : 'start')}
            >
              {recState === 'paused' ? 'Tiếp tục ghi âm' : 'Bắt đầu ghi âm'}
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              className="hp-btn hp-btn-secondary"
              onClick={() => handleRecordingAction('pause')}
            >
              Tạm dừng
            </button>
          )}
          <button
            type="button"
            disabled={busy}
            className="hp-btn hp-btn-danger"
            onClick={() => setEndConfirm(true)}
          >
            Kết thúc &amp; Tạo biên bản
          </button>
        </div>
      }
    >
      {/* Clear 3-step guided workflow banner */}
      <div className="hp-card" style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', alignItems: 'center', padding: '14px 18px', background: 'var(--pri-s)', borderColor: 'var(--pri-l)' }}>
        <strong style={{ color: 'var(--pri-d)' }}>Hướng dẫn nhanh:</strong>
        <span>
          <strong>1.</strong> Bấm <em>Bắt đầu ghi âm</em> →{' '}
          <strong>2.</strong> Theo dõi lời nói &amp; đánh dấu <em>Kết luận</em> →{' '}
          <strong>3.</strong> Bấm <em>Kết thúc &amp; Tạo biên bản</em>
        </span>
        <span style={{ marginLeft: 'auto', fontSize: '0.875rem', color: 'var(--ink2)' }}>
          Kết nối live: <strong>{connectionState === 'connected' ? 'Đã kết nối' : connectionState === 'forbidden' ? 'Không có quyền' : 'Đang chờ'}</strong>
        </span>
      </div>

      {(loadError || actionError) && (
        <div role="alert" style={{ padding: '12px 16px', borderRadius: '8px', background: 'var(--red-s)', border: '1px solid var(--red-l)', color: 'var(--red-h)' }}>
          {loadError || actionError}
        </div>
      )}

      {disconnected.length > 0 && (
        <div role="alert" style={{ padding: '12px 16px', borderRadius: '8px', background: 'var(--red-s)', border: '1px solid var(--red-l)', color: 'var(--red-h)' }}>
          Cảnh báo: {disconnected.map((d) => d.full_name).join(', ')} vừa mất kết nối!
        </div>
      )}

      {endConfirm && (
        <div role="dialog" style={{ background: 'var(--amb-s)', border: '1px solid var(--amb-l)', borderRadius: '10px', padding: '16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          <span>Kết thúc ghi âm và chuyển sang xử lý biên bản?</span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button type="button" disabled={busy} className="hp-btn hp-btn-danger hp-btn-sm" onClick={() => handleRecordingAction('end')}>
              Xác nhận kết thúc
            </button>
            <button type="button" className="hp-btn hp-btn-secondary hp-btn-sm" onClick={() => setEndConfirm(false)}>
              Hủy
            </button>
          </div>
        </div>
      )}

      <div className="hp-card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '12px', padding: '14px 16px' }}>
        <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 600, cursor: 'pointer' }}>
          <input type="checkbox" checked={uncertainOnly} onChange={(e) => setUncertainOnly(e.target.checked)} style={{ width: '20px', height: '20px', accentColor: 'var(--pri)' }} />
          Chỉ hiện câu có từ còn nghi / LLM đoán
        </label>
        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
          <span>Phụ trách mặc định:</span>
          <select className="hp-select" value={assignee} onChange={(e) => setAssignee(e.target.value)} style={{ height: '38px', lineHeight: '36px' }}>
            {(meeting?.participants ?? []).length === 0 ? (
              <option value="">Chưa có thành viên</option>
            ) : (
              (meeting?.participants ?? []).map((p) => (
                <option key={p.user_id} value={p.full_name}>
                  {p.full_name}
                </option>
              ))
            )}
          </select>
          <input type="date" className="hp-input" value={dueDate} onChange={(e) => setDueDate(e.target.value)} style={{ height: '38px' }} />
        </div>
      </div>

      <section className="hp-card" style={{ display: 'grid', gap: '10px' }}>
        {displayedLines.length === 0 ? (
          <div className="hp-empty">
            {recState === 'ready'
              ? 'Chưa bắt đầu ghi âm. Nhấn "Bắt đầu ghi âm" ở góc trên bên phải để mở phiên.'
              : 'Đang chờ lời nói từ phòng họp… (Tính năng nhận dạng giọng nói trực tiếp sẽ được kết nối ở phần AI.)'}
          </div>
        ) : (
          displayedLines.map((line) => (
            <div key={line.id} className={`ln ${line.is_conclusion ? 'kl' : ''}`} style={{ justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '8px' }}>
              <div style={{ flex: 1, minWidth: '240px' }}>
                <div style={{ fontWeight: 600 }}>
                  {line.speaker_name} <small style={{ color: 'var(--ink3)', fontWeight: 400 }}>{line.timestamp}</small>
                </div>
                <div className="tx">
                  {line.spans.map((sp) => (
                    <WordProvenancePopover key={sp.id} span={sp} />
                  ))}
                </div>
              </div>
              {!line.is_conclusion && (
                <button
                  type="button"
                  className="hp-btn hp-btn-secondary hp-btn-sm"
                  onClick={() => appendLocalConclusion(line.id, assignee || 'Chưa gán', dueDate)}
                >
                  Đánh dấu Kết luận
                </button>
              )}
            </div>
          ))
        )}
      </section>
    </HoproShell>
  )
}

export default function SecretaryConsolePage() {
  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <SecretaryConsoleContent />
    </RoleGuard>
  )
}
