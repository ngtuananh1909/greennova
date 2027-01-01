import { useEffect, useState } from 'react'
import { Link, useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MinutesDocument } from '../api/types'
import { HoproAudioPlayer } from '../components/HoproAudioPlayer'
import { HoproShell } from '../components/HoproShell'
import { MinutesContentView } from '../components/MinutesContentView'
import { RoleGuard } from '../components/RoleGuard'

function SigningContent() {
  const { id } = useParams<{ id?: string }>()
  const [queue, setQueue] = useState<MinutesDocument[]>([])
  const [selectedId, setSelectedId] = useState<string>(id ?? '')
  const [returnMode, setReturnMode] = useState(false)
  const [returnReason, setReturnReason] = useState('')
  const [reasonError, setReasonError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [statusMessage, setStatusMessage] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const loadQueue = () => {
    setLoadError(null)
    hoproApi
      .listMinutes()
      .then((list) => {
        const waiting = list.filter((m) => m.status === 'waiting_sign' || m.id === id)
        setQueue(waiting.length > 0 ? waiting : list)
        if (id) setSelectedId(id)
      })
      .catch((err: unknown) => {
        setLoadError(
          err instanceof Error
            ? err.message
            : 'Không thể tải hàng đợi ký duyệt.'
        )
      })
  }

  useEffect(() => {
    loadQueue()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  const activeDoc = queue.find((m) => m.id === selectedId) ?? queue[0]

  const handleSign = async () => {
    if (!activeDoc || submitting) return
    setActionError(null)
    setSubmitting(true)
    try {
      await hoproApi.signMinutes(activeDoc.id)
      setQueue((prev) =>
        prev.map((m) => (m.id === activeDoc.id ? { ...m, status: 'signed' } : m))
      )
      setStatusMessage('Đã ký duyệt biên bản thành công.')
      setReturnMode(false)
    } catch (err: unknown) {
      setActionError(
        err instanceof Error ? err.message : 'Không thể ký duyệt biên bản.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  const handleReturn = async () => {
    if (!activeDoc || submitting) return
    if (!returnReason.trim()) {
      setReasonError('Vui lòng nhập lý do trả lại để Thư ký chỉnh sửa.')
      return
    }
    setReasonError(null)
    setActionError(null)
    setSubmitting(true)
    try {
      await hoproApi.returnMinutes(activeDoc.id, returnReason.trim())
      setQueue((prev) =>
        prev.map((m) =>
          m.id === activeDoc.id ? { ...m, status: 'returned', return_reason: returnReason.trim() } : m
        )
      )
      setStatusMessage('Đã trả lại biên bản cho Thư ký.')
      setReturnMode(false)
      setReturnReason('')
    } catch (err: unknown) {
      setActionError(
        err instanceof Error ? err.message : 'Không thể trả lại biên bản.'
      )
    } finally {
      setSubmitting(false)
    }
  }

  return (
      <HoproShell
        title="Ký duyệt biên bản"
        actions={
          <Link
            href="/meetings/new"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              height: '44px',
              padding: '0 16px',
              borderRadius: '8px',
              border: '1px solid #c6cbd5',
              background: '#fff',
              color: '#1a1d24',
              fontWeight: 600,
              textDecoration: 'none',
            }}
          >
            + Tạo cuộc họp
          </Link>
        }
      >
        {loadError && (
          <div role="alert" className="hp-alert hp-alert-danger">
            <span>{loadError}</span>
            <button
              type="button"
              className="hp-btn hp-btn-secondary hp-btn-sm"
              onClick={loadQueue}
            >
              Thử lại
            </button>
          </div>
        )}
        {actionError && (
          <div role="alert" className="hp-alert hp-alert-danger">
            <span>{actionError}</span>
          </div>
        )}
        {statusMessage && (
          <div style={{ padding: '12px 16px', borderRadius: '8px', background: '#eaf4ed', border: '1px solid #a8d1b6', color: '#17602f', fontWeight: 600 }}>
            {statusMessage}
          </div>
        )}

        {!activeDoc ? (
          <div style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '28px', textAlign: 'center' }}>
            Không có biên bản nào đang chờ ký duyệt.
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '16px', alignItems: 'start' }}>
            {/* Left: Queue + 3-Conclusion Executive Summary + Source Audio */}
            <div style={{ display: 'grid', gap: '14px' }}>
              <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '16px', display: 'grid', gap: '8px' }}>
                <h2 style={{ margin: 0 }}>Hàng đợi chờ ký ({queue.length})</h2>
                {queue.map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => setSelectedId(m.id)}
                    style={{
                      textAlign: 'left',
                      padding: '10px 12px',
                      borderRadius: '8px',
                      border: m.id === activeDoc.id ? '2px solid #1f7a3f' : '1px solid #e1e4ea',
                      background: m.id === activeDoc.id ? '#f6fbf7' : '#fff',
                      cursor: 'pointer',
                    }}
                  >
                    <div style={{ fontWeight: 600 }}>{m.meeting_title}</div>
                    <div style={{ fontSize: '0.875rem', color: '#626977' }}>{m.doc_number} · {m.status}</div>
                  </button>
                ))}
              </section>

              <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '16px', display: 'grid', gap: '10px' }}>
                <h2 style={{ margin: 0 }}>Tóm tắt 3 kết luận chính</h2>
                {activeDoc.conclusions.slice(0, 3).map((c) => (
                  <div key={c.id} style={{ border: '1px solid #e1e4ea', borderRadius: '8px', padding: '12px', display: 'grid', gap: '8px' }}>
                    <div style={{ fontWeight: 600 }}>{c.index}. {c.content}</div>
                    <div style={{ fontSize: '0.875rem', color: '#474d5b' }}>
                      Phụ trách: {c.assignee} · Hạn: {c.due_date}
                    </div>
                    <HoproAudioPlayer disabled={activeDoc.audio_deleted} label={`Nghe âm thanh kết luận ${c.index}`} durationLabel="00:11" />
                  </div>
                ))}

                <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', marginTop: '4px' }}>
                  <button
                    type="button"
                    disabled={activeDoc.status === 'signed'}
                    onClick={handleSign}
                    style={{ height: '48px', padding: '0 20px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600, cursor: 'pointer' }}
                  >
                    {activeDoc.status === 'signed' ? 'Đã ký duyệt' : 'Ký duyệt biên bản'}
                  </button>
                  <button
                    type="button"
                    onClick={() => setReturnMode((v) => !v)}
                    style={{ height: '48px', padding: '0 18px', borderRadius: '8px', border: '1px solid #f0b4bb', background: '#fff', color: '#c4273a', fontWeight: 600, cursor: 'pointer' }}
                  >
                    Trả lại thư ký
                  </button>
                </div>

                {returnMode && (
                  <div style={{ display: 'grid', gap: '8px', paddingTop: '8px', borderTop: '1px solid #e1e4ea' }}>
                    <textarea
                      placeholder="Nhập lý do trả lại (bắt buộc)…"
                      value={returnReason}
                      onChange={(e) => setReturnReason(e.target.value)}
                      style={{ minHeight: '84px', padding: '10px 12px', borderRadius: '8px', border: '1px solid #858c9b' }}
                    />
                    {reasonError && <div role="alert" style={{ color: '#c4273a', fontWeight: 500 }}>{reasonError}</div>}
                    <button
                      type="button"
                      onClick={handleReturn}
                      style={{ height: '42px', width: 'fit-content', padding: '0 18px', borderRadius: '8px', border: 0, background: '#c4273a', color: '#fff', fontWeight: 600 }}
                    >
                      Xác nhận trả lại
                    </button>
                  </div>
                )}
              </section>
            </div>

            {/* Right: Full Official .doc Minutes */}
            <section className="doc" style={{ border: '1px solid #c6cbd5', borderRadius: '10px', padding: '28px', minHeight: '520px' }}>
              <div style={{ textAlign: 'center', marginBottom: '18px' }}>
                <div style={{ fontWeight: 700 }}>{activeDoc.header_org}</div>
                <div>{activeDoc.doc_number}</div>
                <h2 style={{ marginTop: '12px' }}>BIÊN BẢN CUỘC HỌP</h2>
                <div>{activeDoc.meeting_title} ({activeDoc.meeting_date})</div>
              </div>
              <MinutesContentView content={activeDoc.content_json} />
            </section>
          </div>
        )}
      </HoproShell>
  )
}

export default function SigningPage() {
  return (
    <RoleGuard allowedRoles={['chair']}>
      <SigningContent />
    </RoleGuard>
  )
}
