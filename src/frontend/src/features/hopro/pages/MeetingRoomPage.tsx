import { useEffect, useState } from 'react'
import { useLocation, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MeetingDetail } from '../api/types'
import { useLiveTranscriptWS } from '../api/useLiveTranscriptWS'
import { WordProvenancePopover } from '../components/WordProvenancePopover'
import { RoleGuard } from '../components/RoleGuard'

function MeetingRoomContent() {
  const { id } = useParams<{ id: string }>()
  const [, navigate] = useLocation()
  const [meeting, setMeeting] = useState<MeetingDetail | null>(null)
  const { lines, setLines, connectionState, isForbidden, error: wsError } = useLiveTranscriptWS(id ?? '')
  const [activeTab, setActiveTab] = useState<'transcript' | 'conclusions' | 'participants'>('transcript')
  const [muted, setMuted] = useState(false)
  const [handRaised, setHandRaised] = useState(false)
  const [searchQuery, setSearchQuery] = useState('')
  const [leaveConfirm, setLeaveConfirm] = useState(false)
  const [ended, setEnded] = useState(false)

  useEffect(() => {
    if (!id) return
    hoproApi.getMeeting(id).then(setMeeting).catch(() => {})
  }, [id])

  const handleCandidateSelect = (spanId: string, candidate: string) => {
    setLines((prev) =>
      prev.map((line) => ({
        ...line,
        spans: line.spans.map((sp) =>
          sp.id === spanId ? { ...sp, text: candidate, kind: 'ok', source: 'người nói' } : sp
        ),
      }))
    )
  }

  if (ended) {
    return (
      <div className="hp mt" style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: '24px' }}>
        <div style={{ background: '#2b2f38', borderRadius: '12px', padding: '28px', maxWidth: '460px', textAlign: 'center' }}>
          <h1 style={{ color: '#fff' }}>Bạn đã rời phòng họp</h1>
          <p style={{ color: '#c6cbd5', margin: '10px 0 20px' }}>
            Phiên họp vẫn được lưu bản gỡ băng tự động cho Thư ký tổng hợp.
          </p>
          <div style={{ display: 'flex', gap: '12px', justifyContent: 'center' }}>
            <button
              type="button"
              onClick={() => setEnded(false)}
              style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}
            >
              Vào lại phòng
            </button>
            <button
              type="button"
              onClick={() => navigate('/home')}
              style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: '1px solid #c6cbd5', background: 'transparent', color: '#fff' }}
            >
              Về trang chủ
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
      <div className="hp mt" style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
        {/* Header bar */}
        <header
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            padding: '12px 20px',
            borderBottom: '1px solid #2b2f38',
            gap: '12px',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
            <span className="rec">ĐANG GHI ÂM</span>
            <strong style={{ fontSize: '1rem' }}>{meeting?.title ?? 'Phòng họp trực tiếp HopRo'}</strong>
          </div>
          <span style={{ fontSize: '0.875rem', color: isForbidden ? '#f0b4bb' : '#c6cbd5' }}>
            WS: {isForbidden ? '403 Không có quyền' : connectionState === 'connected' ? 'Trực tiếp' : wsError ? 'Lỗi kết nối' : 'Đang kết nối'}
          </span>
        </header>

        {/* Main split: Video grid + Side panel */}
        <div
          style={{
            flex: 1,
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
            gap: '16px',
            padding: '16px',
            minHeight: 0,
          }}
        >
          {/* Video tiles */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '12px', alignContent: 'start' }}>
            {(meeting?.participants ?? []).length === 0 ? (
              <div className="tile" style={{ minHeight: '180px', padding: '16px', color: '#c6cbd5' }}>
                Đang chờ thành viên tham gia phòng họp…
              </div>
            ) : (
              (meeting?.participants ?? []).map((p) => (
              <div
                key={p.user_id}
                className={`tile ${p.is_speaking ? 'talk' : ''}`}
                style={{ minHeight: '180px', padding: '16px' }}
              >
                <div
                  style={{
                    width: '56px',
                    height: '56px',
                    borderRadius: '50%',
                    background: '#1f7a3f',
                    display: 'grid',
                    placeItems: 'center',
                    fontWeight: 700,
                    fontSize: '1.25rem',
                  }}
                >
                  {p.full_name.slice(0, 2).toUpperCase()}
                </div>
                <div
                  style={{
                    position: 'absolute',
                    left: '10px',
                    bottom: '10px',
                    padding: '4px 10px',
                    borderRadius: '6px',
                    background: 'rgba(10, 12, 16, 0.72)',
                    fontSize: '0.9375rem',
                  }}
                >
                  {p.full_name} {p.is_muted ? '🔇' : '🎙️'}
                </div>
              </div>
            )))}
          </div>

          {/* Right light panel (.pan) */}
          <aside className="pan" style={{ background: '#ffffff', color: '#1a1d24', borderRadius: '10px', display: 'flex', flexDirection: 'column', maxHeight: '75vh' }}>
            <div style={{ display: 'flex', borderBottom: '1px solid #e1e4ea' }}>
              {[
                ['transcript', 'Lời nói'],
                ['conclusions', 'Kết luận'],
                ['participants', 'Người dự'],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setActiveTab(key as typeof activeTab)}
                  style={{
                    flex: 1,
                    height: '48px',
                    border: 0,
                    background: 'none',
                    fontWeight: activeTab === key ? 600 : 500,
                    color: activeTab === key ? '#1f7a3f' : '#474d5b',
                    borderBottom: activeTab === key ? '2px solid #1f7a3f' : '2px solid transparent',
                    cursor: 'pointer',
                  }}
                >
                  {label}
                </button>
              ))}
            </div>

            {activeTab === 'transcript' && (
              <div style={{ padding: '12px', display: 'flex', flexDirection: 'column', gap: '10px', overflowY: 'auto' }}>
                <input
                  type="search"
                  placeholder="Tìm trong lời nói…"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  style={{ height: '40px', padding: '0 12px', borderRadius: '8px', border: '1px solid #c6cbd5' }}
                />
                {lines.map((line) => {
                  const isHit =
                    searchQuery.trim().length > 0 &&
                    line.raw_text.toLowerCase().includes(searchQuery.toLowerCase())
                  return (
                    <div key={line.id} className={`ln ${line.is_conclusion ? 'kl' : ''} ${isHit ? 'hit' : ''}`}>
                      <div style={{ flex: 1 }}>
                        <div style={{ fontWeight: 600, fontSize: '0.9375rem' }}>
                          {line.speaker_name}{' '}
                          <small style={{ color: '#626977', fontWeight: 400 }}>{line.timestamp}</small>
                        </div>
                        <div className="tx">
                          {line.spans.map((sp) => (
                            <WordProvenancePopover
                              key={sp.id}
                              span={sp}
                              onSelectCandidate={handleCandidateSelect}
                            />
                          ))}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}

            {activeTab === 'conclusions' && (
              <div style={{ padding: '14px', display: 'grid', gap: '10px', overflowY: 'auto' }}>
                {lines
                  .filter((l) => l.is_conclusion)
                  .map((l) => (
                    <div key={l.id} style={{ padding: '12px', borderRadius: '8px', background: '#eaf4ed', border: '1px solid #a8d1b6' }}>
                      <div style={{ fontWeight: 600 }}>{l.raw_text}</div>
                      {l.conclusion_assignee && (
                        <div style={{ fontSize: '0.875rem', color: '#474d5b', marginTop: '4px' }}>
                          Phụ trách: {l.conclusion_assignee} · Hạn: {l.conclusion_due_date}
                        </div>
                      )}
                    </div>
                  ))}
              </div>
            )}

            {activeTab === 'participants' && (
              <div style={{ padding: '14px', display: 'grid', gap: '8px', overflowY: 'auto' }}>
                {(meeting?.participants ?? []).map((p) => (
                  <div key={p.user_id} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid #e1e4ea' }}>
                    <span>{p.full_name} ({p.role_in_meeting})</span>
                    <span>{p.is_muted ? 'Tắt mic' : 'Đang mở mic'}</span>
                  </div>
                ))}
              </div>
            )}
          </aside>
        </div>

        {/* Control Bar */}
        <footer
          style={{
            display: 'flex',
            justifyContent: 'center',
            gap: '12px',
            padding: '12px 16px',
            borderTop: '1px solid #2b2f38',
            flexWrap: 'wrap',
          }}
        >
          <button
            type="button"
            onClick={() => setMuted((m) => !m)}
            style={{
              height: '48px',
              padding: '0 18px',
              borderRadius: '8px',
              border: 0,
              background: muted ? '#343945' : '#2f4a3a',
              color: muted ? '#ff9aa4' : '#fff',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            {muted ? 'Bật Micro' : 'Tắt Micro'}
          </button>
          <button
            type="button"
            onClick={() => setHandRaised((h) => !h)}
            style={{
              height: '48px',
              padding: '0 18px',
              borderRadius: '8px',
              border: 0,
              background: handRaised ? '#2f4a3a' : '#343945',
              color: '#fff',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            {handRaised ? 'Hạ tay' : 'Giơ tay'}
          </button>
          <button
            type="button"
            onClick={() => setLeaveConfirm(true)}
            style={{
              height: '48px',
              padding: '0 20px',
              borderRadius: '8px',
              border: 0,
              background: '#c4273a',
              color: '#fff',
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            Rời phòng
          </button>
        </footer>

        {leaveConfirm && (
          <div
            role="dialog"
            style={{
              position: 'fixed',
              inset: 0,
              background: 'rgba(17,20,28,0.6)',
              display: 'grid',
              placeItems: 'center',
              padding: '20px',
              zIndex: 60,
            }}
          >
            <div style={{ background: '#fff', color: '#1a1d24', borderRadius: '12px', padding: '24px', maxWidth: '420px', width: '100%' }}>
              <h2 style={{ marginTop: 0 }}>Xác nhận rời phòng họp?</h2>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', marginTop: '16px' }}>
                <button type="button" onClick={() => setLeaveConfirm(false)} style={{ height: '42px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff' }}>
                  Ở lại
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setLeaveConfirm(false)
                    setEnded(true)
                  }}
                  style={{ height: '42px', padding: '0 16px', borderRadius: '8px', border: 0, background: '#c4273a', color: '#fff', fontWeight: 600 }}
                >
                  Rời phòng
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
  )
}

export default function MeetingRoomPage() {
  return (
    <RoleGuard allowedRoles={['participant', 'secretary', 'chair']}>
      <MeetingRoomContent />
    </RoleGuard>
  )
}
