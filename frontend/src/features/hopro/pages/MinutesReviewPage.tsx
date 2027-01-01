import { useRef, useState } from 'react'
import { useParams } from 'wouter'
import { HoproApiError } from '../api/client'
import {
  useDecideLlmSpanMutation,
  useMinutesQuery,
  useSendMinutesForSigningMutation,
} from '../api/queries'
import { AskAiDrawer } from '../components/AskAiDrawer'
import { HoproAudioPlayer } from '../components/HoproAudioPlayer'
import { HoproShell } from '../components/HoproShell'
import { MinutesContentView } from '../components/MinutesContentView'
import { RoleGuard } from '../components/RoleGuard'

function formatMsToMmSs(ms: number): string {
  const totalSec = Math.max(0, Math.floor(ms / 1000))
  const mm = String(Math.floor(totalSec / 60)).padStart(2, '0')
  const ss = String(totalSec % 60).padStart(2, '0')
  return `${mm}:${ss}`
}

export default function MinutesReviewPage() {
  const { id } = useParams<{ id: string }>()
  const minutesId = id ?? 'min-001'
  const {
    data: doc,
    isLoading,
    isError,
    error,
    refetch,
  } = useMinutesQuery(minutesId)
  const decideMutation = useDecideLlmSpanMutation(minutesId)
  const sendMutation = useSendMinutesForSigningMutation(minutesId)

  const [filterKind, setFilterKind] = useState<'all' | 'llm' | 'luat_so' | 'lech'>('all')
  const [activeTab, setActiveTab] = useState<'summary' | 'document' | 'transcript'>('summary')
  const [showSendModal, setShowSendModal] = useState(false)
  const [showExportModal, setShowExportModal] = useState(false)
  const [askAiOpen, setAskAiOpen] = useState(false)
  const [sendError, setSendError] = useState<string | null>(null)
  const [spanError, setSpanError] = useState<string | null>(null)
  const [savingSpanId, setSavingSpanId] = useState<string | null>(null)
  const [highlightedSpanId, setHighlightedSpanId] = useState<string | null>(null)
  const [activeTimestampNotice, setActiveTimestampNotice] = useState<string | null>(null)

  const spanRefs = useRef<Record<string, HTMLDivElement | null>>({})

  if (isLoading) {
    return (
      <HoproShell title="Rà soát biên bản">
        <div className="hp-card" style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <span className="hp-spinner" aria-hidden="true" />
          <span>Đang tải biên bản…</span>
        </div>
      </HoproShell>
    )
  }

  if (isError || !doc) {
    return (
      <HoproShell title="Rà soát biên bản">
        <div role="alert" className="hp-alert hp-alert-danger">
          <span>
            {error instanceof Error
              ? error.message
              : 'Không thể tải dữ liệu biên bản. Vui lòng thử lại.'}
          </span>
          <button
            type="button"
            className="hp-btn hp-btn-secondary hp-btn-sm"
            onClick={() => void refetch()}
          >
            Thử lại
          </button>
        </div>
      </HoproShell>
    )
  }

  const unapprovedLlm = doc.review_spans.filter(
    (s) => s.kind === 'llm' && !s.approved && !s.rejected
  )
  const filteredSpans = doc.review_spans.filter((s) => {
    if (filterKind === 'llm') return s.kind === 'llm'
    if (filterKind === 'luat_so') return s.source === 'luật số'
    if (filterKind === 'lech') return s.kind === 'lech'
    return true
  })

  const scrollToFirstUnapprovedLlm = () => {
    setFilterKind('llm')
    setActiveTab('transcript')
    const first = unapprovedLlm[0]
    if (!first) return
    setHighlightedSpanId(first.id)
    setTimeout(() => {
      const el = spanRefs.current[first.id]
      el?.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }, 60)
  }

  const handleLlmDecision = async (spanId: string, decision: 'approve' | 'reject') => {
    if (savingSpanId !== null) return
    setSpanError(null)
    setSavingSpanId(spanId)
    try {
      await decideMutation.mutateAsync({
        spanId,
        decision,
        version: doc.version,
      })
      setSendError(null)
      setHighlightedSpanId(null)
    } catch (err: unknown) {
      setSpanError(
        err instanceof Error
          ? err.message
          : 'Không thể lưu quyết định cho từ này. Vui lòng thử lại.'
      )
    } finally {
      setSavingSpanId(null)
    }
  }

  const handleSendForSigning = async () => {
    if (sendMutation.isPending) return
    if (unapprovedLlm.length > 0) {
      setSendError(
        `Còn ${unapprovedLlm.length} từ AI gợi ý (LLM đoán) chưa được rà soát. Vui lòng duyệt hoặc giữ nguyên bản gốc trước khi gửi Chủ trì ký duyệt.`
      )
      setShowSendModal(false)
      scrollToFirstUnapprovedLlm()
      return
    }
    try {
      await sendMutation.mutateAsync()
      setSendError(null)
      setShowSendModal(false)
    } catch (err: unknown) {
      if (
        err instanceof HoproApiError &&
        (err.status === 409 || err.code === 'UNAPPROVED_LLM_GUESS_REMAINING')
      ) {
        setSendError(
          'Vẫn còn từ AI gợi ý chưa được xác nhận. Hệ thống đã đưa bạn tới mục đầu tiên cần rà soát.'
        )
        setShowSendModal(false)
        scrollToFirstUnapprovedLlm()
        return
      }
      setSendError(
        err instanceof Error
          ? err.message
          : 'Không thể gửi biên bản ký duyệt. Vui lòng thử lại.'
      )
      setShowSendModal(false)
    }
  }

  const handleJumpToTimestamp = (ms: number, label?: string) => {
    const formatted = label ?? formatMsToMmSs(ms)
    setActiveTimestampNotice(
      `Đã nhảy tới mốc thời gian [${formatted}] trong bản ghi âm cuộc họp.`
    )
    setActiveTab('transcript')
  }

  const handleExport = (format: 'docx' | 'pdf') => {
    const url = `/api/v1.0/hopro/minutes/${encodeURIComponent(doc.id)}/export/?format=${format}`
    const link = document.createElement('a')
    link.href = url
    link.download = `bien-ban-${doc.id}.${format}`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    setShowExportModal(false)
  }

  const contentObj =
    typeof doc.content_json === 'object' && doc.content_json !== null
      ? doc.content_json
      : null
  const tldrText =
    contentObj?.summary ||
    (doc.conclusions.length > 0
      ? doc.conclusions.map((c) => c.content).join(' • ')
      : 'Chưa có tóm tắt tự động cho cuộc họp này.')

  return (
    <RoleGuard allowedRoles={['secretary', 'chair']}>
      <HoproShell
        title={`Rà soát biên bản: ${doc.doc_number}`}
        actions={
          <div className="hp-row-actions">
            <button
              type="button"
              className="hp-btn hp-btn-secondary"
              onClick={() => setAskAiOpen(true)}
            >
              Hỏi AI về cuộc họp
            </button>
            <button
              type="button"
              className="hp-btn hp-btn-secondary"
              onClick={() => setShowExportModal(true)}
            >
              Xuất .docx / .pdf
            </button>
            <button
              type="button"
              className="hp-btn hp-btn-primary"
              disabled={
                doc.status === 'waiting_sign' ||
                doc.status === 'signed' ||
                sendMutation.isPending
              }
              onClick={() => setShowSendModal(true)}
            >
              {sendMutation.isPending ? 'Đang gửi…' : 'Gửi chủ trì ký duyệt'}
            </button>
          </div>
        }
      >
        {doc.status === 'returned' && doc.return_reason && (
          <div role="alert" className="hp-alert hp-alert-danger">
            <span>
              <strong>Chủ trì trả lại:</strong> {doc.return_reason}
            </span>
          </div>
        )}

        {doc.status === 'waiting_sign' && (
          <div className="hp-alert hp-alert-success">
            <span>Đã gửi Chủ trì ký duyệt.</span>
          </div>
        )}

        {doc.audio_deleted && (
          <div className="hp-alert hp-alert-warn">
            <span>
              Bản ghi âm gốc đã tự động xóa theo chính sách lưu trữ. Bạn vẫn có
              thể chỉnh sửa và xuất biên bản.
            </span>
          </div>
        )}

        {sendError && (
          <div role="alert" className="hp-alert hp-alert-danger">
            <span>{sendError}</span>
          </div>
        )}

        {activeTimestampNotice && (
          <div className="hp-alert hp-alert-success" role="status">
            <span>{activeTimestampNotice}</span>
            <button
              type="button"
              className="hp-btn hp-btn-secondary hp-btn-sm"
              onClick={() => setActiveTimestampNotice(null)}
            >
              Ẩn
            </button>
          </div>
        )}

        {/* Structured AI Meeting UX: TL;DR -> Key Decisions -> Action Items */}
        <section className="hp-tldr-grid" aria-label="Tóm tắt điều hành cuộc họp">
          <article className="hp-tldr-card">
            <h3>Tóm tắt nhanh (TL;DR)</h3>
            <p style={{ margin: 0, color: 'var(--ink2)' }}>{tldrText}</p>
          </article>

          <article className="hp-tldr-card">
            <h3>Quyết định chính ({doc.conclusions.length})</h3>
            {doc.conclusions.length === 0 ? (
              <p className="hp-muted" style={{ margin: 0 }}>
                Chưa ghi nhận quyết định chính thức.
              </p>
            ) : (
              <ul style={{ margin: 0, paddingLeft: '18px', display: 'grid', gap: '6px' }}>
                {doc.conclusions.map((c) => {
                  const ts = formatMsToMmSs(c.audio_start_ms)
                  return (
                    <li key={c.id}>
                      <span>{c.content}</span>{' '}
                      <button
                        type="button"
                        className="hp-ts-btn"
                        onClick={() => handleJumpToTimestamp(c.audio_start_ms, ts)}
                        title={`Nghe đoạn ghi âm lúc ${ts}`}
                      >
                        [{ts}]
                      </button>
                    </li>
                  )
                })}
              </ul>
            )}
          </article>

          <article className="hp-tldr-card">
            <h3>Đầu việc &amp; Người phụ trách</h3>
            {doc.conclusions.length === 0 ? (
              <p className="hp-muted" style={{ margin: 0 }}>
                Chưa có đầu việc được giao.
              </p>
            ) : (
              <ul style={{ margin: 0, paddingLeft: '18px', display: 'grid', gap: '6px' }}>
                {doc.conclusions.map((c) => (
                  <li key={c.id}>
                    <strong>@{c.assignee || 'Chưa phân công'}</strong>
                    {c.due_date ? ` · Hạn: ${c.due_date}` : ''} — {c.content}
                  </li>
                ))}
              </ul>
            )}
          </article>
        </section>

        {/* Secondary Tab Bar keeping raw transcript / full doc organized */}
        <div className="hp-tabs" role="tablist" aria-label="Chế độ xem biên bản">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'summary'}
            className={`hp-tab${activeTab === 'summary' ? ' is-active' : ''}`}
            onClick={() => setActiveTab('summary')}
          >
            Rà soát &amp; Biên bản song song ({unapprovedLlm.length} chờ duyệt)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'document'}
            className={`hp-tab${activeTab === 'document' ? ' is-active' : ''}`}
            onClick={() => setActiveTab('document')}
          >
            Văn bản chính thức (.doc)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'transcript'}
            className={`hp-tab${activeTab === 'transcript' ? ' is-active' : ''}`}
            onClick={() => setActiveTab('transcript')}
          >
            Bản ghi &amp; Từ cần rà soát ({doc.review_spans.length})
          </button>
        </div>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns:
              activeTab === 'summary'
                ? 'repeat(auto-fit, minmax(340px, 1fr))'
                : '1fr',
            gap: '16px',
            alignItems: 'start',
          }}
        >
          {/* Left / Transcript Review Panel */}
          {(activeTab === 'summary' || activeTab === 'transcript') && (
            <section className="hp-card" style={{ display: 'grid', gap: '12px' }}>
              <h2 style={{ margin: 0 }}>Điểm cần rà soát</h2>
              <div className="hp-row-actions">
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
                    className={`hp-tab${filterKind === key ? ' is-active' : ''}`}
                  >
                    {label}
                  </button>
                ))}
              </div>

              {spanError && (
                <div role="alert" className="hp-alert hp-alert-danger">
                  <span>{spanError}</span>
                </div>
              )}

              {unapprovedLlm.length === 0 && (
                <div className="hp-alert hp-alert-success">
                  <span>Không còn từ LLM đoán chờ duyệt ✓</span>
                </div>
              )}

              {filteredSpans.map((sp) => {
                const isSavingThis = savingSpanId === sp.id
                const isHighlighted = highlightedSpanId === sp.id
                return (
                  <div
                    key={sp.id}
                    ref={(el) => {
                      spanRefs.current[sp.id] = el
                    }}
                    className={isHighlighted ? 'hp-span-highlight' : undefined}
                    style={{
                      border: '1px solid var(--line)',
                      borderRadius: '8px',
                      padding: '14px',
                      display: 'grid',
                      gap: '8px',
                    }}
                  >
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                      }}
                    >
                      <span className={`wd ${sp.kind ?? 'doi'}`}>{sp.text}</span>
                      <span className="hp-muted" style={{ fontSize: '0.8125rem' }}>
                        {sp.source}
                      </span>
                    </div>
                    <div style={{ fontSize: '0.9375rem', color: 'var(--ink2)' }}>
                      {sp.context_before} <strong>[{sp.text}]</strong> {sp.context_after}
                    </div>
                    {sp.original_asr && (
                      <div className="hp-muted" style={{ fontSize: '0.875rem' }}>
                        Âm gốc ASR: &ldquo;{sp.original_asr}&rdquo;
                      </div>
                    )}
                    <HoproAudioPlayer disabled={doc.audio_deleted} durationLabel="00:08" />
                    {sp.kind === 'llm' && !sp.approved && !sp.rejected && (
                      <div className="hp-row-actions">
                        <button
                          type="button"
                          className="hp-btn hp-btn-primary hp-btn-sm"
                          disabled={savingSpanId !== null}
                          onClick={() => void handleLlmDecision(sp.id, 'approve')}
                        >
                          {isSavingThis ? (
                            <>
                              <span className="hp-spinner" aria-hidden="true" />
                              Đang lưu…
                            </>
                          ) : (
                            'Duyệt từ LLM đoán'
                          )}
                        </button>
                        <button
                          type="button"
                          className="hp-btn hp-btn-secondary hp-btn-sm"
                          disabled={savingSpanId !== null}
                          onClick={() => void handleLlmDecision(sp.id, 'reject')}
                        >
                          Giữ nguyên gốc
                        </button>
                      </div>
                    )}
                  </div>
                )
              })}
            </section>
          )}

          {/* Right / Official .doc View */}
          {(activeTab === 'summary' || activeTab === 'document') && (
            <section
              className={`doc ${doc.status === 'draft' ? 'hp-watermark' : ''}`}
              data-watermark={
                doc.status === 'draft' ? 'bản gỡ tự động, chưa kiểm tra' : undefined
              }
              style={{
                border: '1px solid var(--line2)',
                borderRadius: '10px',
                padding: '28px',
                minHeight: '520px',
              }}
            >
              <div style={{ textAlign: 'center', marginBottom: '18px' }}>
                <div style={{ fontWeight: 700 }}>{doc.header_org}</div>
                <div>{doc.doc_number}</div>
                <h2 style={{ marginTop: '12px' }}>BIÊN BẢN CUỘC HỌP</h2>
                <div>
                  {doc.meeting_title} ({doc.meeting_date})
                </div>
              </div>
              <MinutesContentView content={doc.content_json} />
            </section>
          )}
        </div>

        {showSendModal && (
          <div
            role="dialog"
            aria-modal="true"
            style={{
              position: 'fixed',
              inset: 0,
              background: 'rgba(17,20,28,0.5)',
              display: 'grid',
              placeItems: 'center',
              padding: '20px',
              zIndex: 60,
            }}
          >
            <div className="hp-card" style={{ maxWidth: '440px', width: '100%' }}>
              <h2 style={{ marginTop: 0 }}>Gửi biên bản cho Chủ trì ký duyệt?</h2>
              <p style={{ color: 'var(--ink2)' }}>
                Hệ thống kiểm tra tất cả từ LLM đoán phải được Thư ký duyệt trước
                khi gửi.
              </p>
              <div className="hp-row-actions" style={{ justifyContent: 'flex-end' }}>
                <button
                  type="button"
                  className="hp-btn hp-btn-secondary"
                  disabled={sendMutation.isPending}
                  onClick={() => setShowSendModal(false)}
                >
                  Hủy
                </button>
                <button
                  type="button"
                  className="hp-btn hp-btn-primary"
                  disabled={sendMutation.isPending}
                  onClick={() => void handleSendForSigning()}
                >
                  {sendMutation.isPending ? 'Đang gửi…' : 'Gửi ký duyệt'}
                </button>
              </div>
            </div>
          </div>
        )}

        {showExportModal && (
          <div
            role="dialog"
            aria-modal="true"
            style={{
              position: 'fixed',
              inset: 0,
              background: 'rgba(17,20,28,0.5)',
              display: 'grid',
              placeItems: 'center',
              padding: '20px',
              zIndex: 60,
            }}
          >
            <div
              className="hp-card"
              style={{ maxWidth: '440px', width: '100%', display: 'grid', gap: '12px' }}
            >
              <h2 style={{ margin: 0 }}>Xuất biên bản cuộc họp</h2>
              <button
                type="button"
                className="hp-btn hp-btn-primary"
                onClick={() => handleExport('docx')}
              >
                Tải file Word (.docx)
              </button>
              <button
                type="button"
                className="hp-btn hp-btn-secondary"
                onClick={() => handleExport('pdf')}
              >
                Tải file PDF (.pdf)
              </button>
              <button
                type="button"
                className="hp-btn hp-btn-secondary"
                onClick={() => setShowExportModal(false)}
              >
                Đóng
              </button>
            </div>
          </div>
        )}

        <AskAiDrawer
          open={askAiOpen}
          meetingId={doc.meeting_id || doc.id}
          meetingTitle={doc.meeting_title}
          onClose={() => setAskAiOpen(false)}
          onJumpToTimestamp={handleJumpToTimestamp}
        />
      </HoproShell>
    </RoleGuard>
  )
}
