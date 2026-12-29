import { useEffect, useState } from 'react'
import { useParams } from 'wouter'
import { hoproApi } from '../api/client'
import type { MinutesDocument } from '../api/types'
import { HoproAudioPlayer } from '../components/HoproAudioPlayer'
import { HoproShell } from '../components/HoproShell'
import { MinutesContentView } from '../components/MinutesContentView'
import { RoleGuard } from '../components/RoleGuard'

export default function MinutesReviewPage() {
  const { id } = useParams<{ id: string }>()
  const [doc, setDoc] = useState<MinutesDocument | null>(null)
  const [filterKind, setFilterKind] = useState<'all' | 'llm' | 'luat_so' | 'lech'>('all')
  const [showSendModal, setShowSendModal] = useState(false)
  const [showExportModal, setShowExportModal] = useState(false)
  const [sendError, setSendError] = useState<string | null>(null)

  useEffect(() => {
    hoproApi.getMinutes(id ?? 'min-001').then(setDoc)
  }, [id])

  if (!doc) {
    return (
      <HoproShell title="Rà soát biên bản">
        <div>Đang tải biên bản…</div>
      </HoproShell>
    )
  }

  const unapprovedLlm = doc.review_spans.filter((s) => s.kind === 'llm' && !s.approved && !s.rejected)
  const filteredSpans = doc.review_spans.filter((s) => {
    if (filterKind === 'llm') return s.kind === 'llm'
    if (filterKind === 'luat_so') return s.source === 'luật số'
    if (filterKind === 'lech') return s.kind === 'lech'
    return true
  })

  const handleLlmDecision = async (spanId: string, decision: 'approve' | 'reject') => {
    const updated = await hoproApi.decideLlmSpan(doc.id, spanId, decision, undefined, doc.version)
    const nextVersion = 'version' in updated && typeof updated.version === 'number' ? updated.version : doc.version + 1
    setDoc((prev) =>
      prev
        ? {
            ...prev,
            version: nextVersion,
            review_spans: prev.review_spans.map((s) =>
              s.id === spanId
                ? {
                    ...s,
                    approved: decision === 'approve',
                    rejected: decision === 'reject',
                    kind: decision === 'approve' ? 'ok' : 'doi',
                    text: decision === 'reject' && s.original_asr ? s.original_asr : s.text,
                  }
                : s
            ),
          }
        : prev
    )
    setSendError(null)
  }

  const handleSendForSigning = async () => {
    if (unapprovedLlm.length > 0) {
      setSendError(
        `409 UNAPPROVED_LLM_GUESS_REMAINING: Còn ${unapprovedLlm.length} từ LLM đoán chưa duyệt. Vui lòng duyệt hoặc giữ nguyên gốc trước khi gửi Chủ trì ký.`
      )
      setFilterKind('llm')
      setShowSendModal(false)
      return
    }
    await hoproApi.sendMinutesForSigning(doc.id)
    setDoc((prev) => (prev ? { ...prev, status: 'waiting_sign' } : prev))
    setShowSendModal(false)
  }

  const handleExport = (format: 'docx' | 'pdf') => {
    const url = hoproApi.getMinutesExportUrl(doc.id, format)
    const link = document.createElement('a')
    link.href = url
    link.download = `bien-ban-${doc.id}.${format}`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    setShowExportModal(false)
  }

  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <HoproShell
        title={`Rà soát biên bản: ${doc.doc_number}`}
        actions={
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={() => setShowExportModal(true)}
              style={{ height: '44px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff', fontWeight: 600 }}
            >
              Xuất .docx / .pdf
            </button>
            <button
              type="button"
              disabled={doc.status === 'waiting_sign' || doc.status === 'signed'}
              onClick={() => setShowSendModal(true)}
              style={{ height: '44px', padding: '0 18px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}
            >
              Gửi chủ trì ký duyệt
            </button>
          </div>
        }
      >
        {doc.status === 'returned' && doc.return_reason && (
          <div role="alert" style={{ padding: '12px 16px', borderRadius: '8px', background: '#fdedef', border: '1px solid #f0b4bb', color: '#a51e2f' }}>
            <strong>Chủ trì trả lại:</strong> {doc.return_reason}
          </div>
        )}

        {doc.status === 'waiting_sign' && (
          <div style={{ padding: '12px 16px', borderRadius: '8px', background: '#eaf4ed', border: '1px solid #a8d1b6', color: '#17602f', fontWeight: 600 }}>
            Đã gửi Chủ trì ký duyệt.
          </div>
        )}

        {doc.audio_deleted && (
          <div style={{ padding: '12px 16px', borderRadius: '8px', background: '#fff5df', border: '1px solid #e8bd5e', color: '#855000' }}>
            410 AUDIO_DELETED: Bản ghi âm gốc đã tự động xóa theo chính sách lưu trữ. Bạn vẫn có thể chỉnh sửa và xuất biên bản.
          </div>
        )}

        {sendError && (
          <div role="alert" style={{ padding: '12px 16px', borderRadius: '8px', background: '#fdedef', border: '1px solid #f0b4bb', color: '#a51e2f', fontWeight: 600 }}>
            {sendError}
          </div>
        )}

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: '16px', alignItems: 'start' }}>
          {/* Left: PAGE-028 LLM đoán & luật số Provenance Review Panel */}
          <section style={{ background: '#fff', border: '1px solid #e1e4ea', borderRadius: '10px', padding: '18px', display: 'grid', gap: '12px' }}>
            <h2 style={{ margin: 0 }}>Điểm cần rà soát (PAGE-028)</h2>
            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              {[
                ['all', 'Tất cả'],
                ['llm', `LLM đoán (${unapprovedLlm.length})`],
                ['luat_so', 'Luật số'],
                ['lech', 'Lệch lời nói'],
              ].map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setFilterKind(key as typeof filterKind)}
                  style={{
                    height: '36px',
                    padding: '0 12px',
                    borderRadius: '6px',
                    border: filterKind === key ? '1px solid #5b21b6' : '1px solid #c6cbd5',
                    background: filterKind === key ? '#f3e8ff' : '#fff',
                    color: filterKind === key ? '#5b21b6' : '#474d5b',
                    fontWeight: 600,
                    cursor: 'pointer',
                  }}
                >
                  {label}
                </button>
              ))}
            </div>

            {unapprovedLlm.length === 0 && (
              <div style={{ padding: '10px 12px', borderRadius: '8px', background: '#eaf4ed', color: '#17602f', fontWeight: 600 }}>
                Không còn từ LLM đoán chờ duyệt ✓
              </div>
            )}

            {filteredSpans.map((sp) => (
              <div key={sp.id} style={{ border: '1px solid #e1e4ea', borderRadius: '8px', padding: '14px', display: 'grid', gap: '8px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span className={`wd ${sp.kind ?? 'doi'}`}>{sp.text}</span>
                  <span style={{ fontSize: '0.8125rem', color: '#626977' }}>{sp.source}</span>
                </div>
                <div style={{ fontSize: '0.9375rem', color: '#474d5b' }}>
                  {sp.context_before} <strong>[{sp.text}]</strong> {sp.context_after}
                </div>
                {sp.original_asr && (
                  <div style={{ fontSize: '0.875rem', color: '#626977' }}>
                    Âm gốc ASR: &ldquo;{sp.original_asr}&rdquo;
                  </div>
                )}
                <HoproAudioPlayer disabled={doc.audio_deleted} durationLabel="00:08" />
                {sp.kind === 'llm' && !sp.approved && !sp.rejected && (
                  <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      onClick={() => handleLlmDecision(sp.id, 'approve')}
                      style={{ height: '38px', padding: '0 14px', borderRadius: '6px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}
                    >
                      Duyệt từ LLM đoán
                    </button>
                    <button
                      type="button"
                      onClick={() => handleLlmDecision(sp.id, 'reject')}
                      style={{ height: '38px', padding: '0 14px', borderRadius: '6px', border: '1px solid #c6cbd5', background: '#fff', fontWeight: 600 }}
                    >
                      Giữ nguyên gốc
                    </button>
                  </div>
                )}
              </div>
            ))}
          </section>

          {/* Right: Serif .doc Editor with Watermark */}
          <section
            className={`doc ${doc.status === 'draft' ? 'hp-watermark' : ''}`}
            data-watermark={doc.status === 'draft' ? 'bản gỡ tự động, chưa kiểm tra' : undefined}
            style={{
              border: '1px solid #c6cbd5',
              borderRadius: '10px',
              padding: '28px',
              minHeight: '520px',
            }}
          >
            <div style={{ textAlign: 'center', marginBottom: '18px' }}>
              <div style={{ fontWeight: 700 }}>{doc.header_org}</div>
              <div>{doc.doc_number}</div>
              <h2 style={{ marginTop: '12px' }}>BIÊN BẢN CUỘC HỌP</h2>
              <div>{doc.meeting_title} ({doc.meeting_date})</div>
            </div>
            <MinutesContentView content={doc.content_json} />
          </section>
        </div>

        {showSendModal && (
          <div role="dialog" style={{ position: 'fixed', inset: 0, background: 'rgba(17,20,28,0.5)', display: 'grid', placeItems: 'center', padding: '20px', zIndex: 60 }}>
            <div style={{ background: '#fff', borderRadius: '12px', padding: '24px', maxWidth: '440px', width: '100%' }}>
              <h2 style={{ marginTop: 0 }}>Gửi biên bản cho Chủ trì ký duyệt?</h2>
              <p style={{ color: '#474d5b' }}>Hệ thống kiểm tra tất cả từ LLM đoán phải được Thư ký duyệt trước khi gửi.</p>
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
                <button type="button" onClick={() => setShowSendModal(false)} style={{ height: '42px', padding: '0 16px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff' }}>Hủy</button>
                <button type="button" onClick={handleSendForSigning} style={{ height: '42px', padding: '0 16px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}>Gửi ký duyệt</button>
              </div>
            </div>
          </div>
        )}

        {showExportModal && (
          <div role="dialog" style={{ position: 'fixed', inset: 0, background: 'rgba(17,20,28,0.5)', display: 'grid', placeItems: 'center', padding: '20px', zIndex: 60 }}>
            <div style={{ background: '#fff', borderRadius: '12px', padding: '24px', maxWidth: '440px', width: '100%', display: 'grid', gap: '12px' }}>
              <h2 style={{ margin: 0 }}>Xuất biên bản cuộc họp</h2>
              <button type="button" onClick={() => handleExport('docx')} style={{ height: '44px', borderRadius: '8px', border: 0, background: '#1f7a3f', color: '#fff', fontWeight: 600 }}>
                Tải file Word (.docx)
              </button>
              <button type="button" onClick={() => handleExport('pdf')} style={{ height: '44px', borderRadius: '8px', border: '1px solid #c6cbd5', background: '#fff', fontWeight: 600 }}>
                Tải file PDF (.pdf)
              </button>
              <button type="button" onClick={() => setShowExportModal(false)} style={{ height: '40px', borderRadius: '8px', border: 0, background: 'none', color: '#474d5b' }}>
                Đóng
              </button>
            </div>
          </div>
        )}
      </HoproShell>
    </RoleGuard>
  )
}
