import { Fragment, useEffect, useRef, useState } from 'react'
import { apiUrl } from '@/api/apiUrl'
import { useConfig } from '@/api/useConfig'
import { getAuthHeaders } from '../api/client'
import { isHoproAiEnabled } from '../utils/featureFlags'

const IS_MOCK_API = import.meta.env.VITE_HOPRO_MOCK_API === 'true'

const QUICK_PROMPTS = [
  'Tóm tắt 3 ý chính',
  'Liệt kê đầu việc & người phụ trách',
  'Có rủi ro hoặc ý kiến chưa thống nhất nào không?',
  'Soạn email thông báo kết luận',
] as const

interface AskAiDrawerProps {
  open: boolean
  meetingId: string
  meetingTitle?: string
  onClose: () => void
  onJumpToTimestamp?: (ms: number, label: string) => void
}

function parseTimestampToMs(mmss: string): number {
  const parts = mmss.split(':').map(Number)
  if (parts.length !== 2 || Number.isNaN(parts[0]) || Number.isNaN(parts[1])) {
    return 0
  }
  return (parts[0] * 60 + parts[1]) * 1000
}

function renderWithTimestamps(
  text: string,
  onJump?: (ms: number, label: string) => void
) {
  const regex = /\[(\d{1,2}:\d{2})\]/g
  const parts: Array<string | { ts: string }> = []
  let lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index))
    }
    parts.push({ ts: match[1] })
    lastIndex = regex.lastIndex
  }
  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex))
  }

  return parts.map((part, idx) => {
    if (typeof part === 'string') {
      return <Fragment key={idx}>{part}</Fragment>
    }
    return (
      <button
        key={`${part.ts}-${idx}`}
        type="button"
        className="hp-ts-btn"
        onClick={() => onJump?.(parseTimestampToMs(part.ts), part.ts)}
        title={`Nhảy tới mốc ${part.ts}`}
      >
        [{part.ts}]
      </button>
    )
  })
}

export function AskAiDrawer({
  open,
  meetingId,
  meetingTitle,
  onClose,
  onJumpToTimestamp,
}: AskAiDrawerProps) {
  const { data: configData } = useConfig()
  const aiEnabled = isHoproAiEnabled(configData)
  const [question, setQuestion] = useState('')
  const [answer, setAnswer] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const abortRef = useRef<AbortController | null>(null)
  const inputRef = useRef<HTMLTextAreaElement | null>(null)

  useEffect(() => {
    if (!open) {
      abortRef.current?.abort()
      return
    }
    const timer = setTimeout(() => inputRef.current?.focus(), 60)
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onClose()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [open, onClose])

  if (!open) return null

  const stopStreaming = () => {
    abortRef.current?.abort()
    abortRef.current = null
    setIsStreaming(false)
  }

  const submitQuestion = async (promptText: string) => {
    const trimmed = promptText.trim()
    if (!trimmed) return

    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller

    setQuestion(trimmed)
    setError(null)
    setAnswer('')
    setIsStreaming(true)

    try {
      if (IS_MOCK_API) {
        const mockReply =
          `Dựa trên nội dung cuộc họp (${meetingTitle ?? meetingId}):\n` +
          `1. Phân xưởng RFCC báo cáo lưu lượng hơi nước 45,2 tấn/giờ [02:14].\n` +
          `2. Van điều áp PV-104 dao động nhẹ quanh 12,5 bar, cần hiệu chỉnh trong ca chiều [03:05].\n` +
          `3. Kết luận: Giao anh Lê Quảng Nam hoàn thành hiệu chỉnh trước 17:00 [04:12].`
        for (const chunk of mockReply.split(' ')) {
          if (controller.signal.aborted) break
          await new Promise((r) => setTimeout(r, 18))
          setAnswer((prev) => (prev ? `${prev} ${chunk}` : chunk))
        }
        return
      }

      const res = await fetch(
        apiUrl(`/hopro/meetings/${encodeURIComponent(meetingId)}/ask-ai/`),
        {
          method: 'POST',
          credentials: 'include',
          signal: controller.signal,
          headers: {
            'Content-Type': 'application/json',
            Accept: 'text/event-stream',
            ...getAuthHeaders(),
          },
          body: JSON.stringify({ question: trimmed }),
        }
      )

      if (!res.ok) {
        throw new Error(
          res.status === 403
            ? 'Bạn không có quyền đặt câu hỏi AI cho cuộc họp này.'
            : `Không thể kết nối trợ lý AI (mã ${res.status}).`
        )
      }

      if (!res.body) {
        const fallbackText = await res.text()
        setAnswer(fallbackText)
        return
      }

      const reader = res.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() ?? ''

        for (const rawLine of lines) {
          const line = rawLine.trim()
          if (!line.startsWith('data:')) continue
          const payload = line.slice(5).trim()
          if (!payload || payload === '[DONE]') continue
          try {
            const parsed = JSON.parse(payload) as {
              delta?: string
              text?: string
              content?: string
              error?: string
            }
            if (parsed.error) {
              throw new Error(parsed.error)
            }
            const token = parsed.delta ?? parsed.text ?? parsed.content ?? ''
            if (token) {
              setAnswer((prev) => prev + token)
            }
          } catch (parseErr) {
            if (parseErr instanceof SyntaxError) {
              setAnswer((prev) => prev + payload)
            } else {
              throw parseErr
            }
          }
        }
      }
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        return
      }
      setError(
        err instanceof Error
          ? err.message
          : 'Đã xảy ra lỗi khi hỏi trợ lý AI.'
      )
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null
      }
      setIsStreaming(false)
    }
  }

  return (
    <div
      className="hp-drawer-backdrop"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
      }}
    >
      <aside
        className="hp-drawer"
        role="dialog"
        aria-modal="true"
        aria-labelledby="ask-ai-drawer-title"
      >
        <header className="hp-drawer-header">
          <div>
            <h2 id="ask-ai-drawer-title" style={{ margin: 0 }}>
              Hỏi AI về cuộc họp
            </h2>
            {meetingTitle && (
              <div className="hp-muted" style={{ fontSize: '0.875rem' }}>
                {meetingTitle}
              </div>
            )}
          </div>
          <button
            type="button"
            className="hp-btn hp-btn-secondary hp-btn-sm"
            onClick={onClose}
            aria-label="Đóng bảng hỏi AI"
          >
            ✕ Đóng
          </button>
        </header>

        <div className="hp-drawer-body">
          {!aiEnabled && (
            <div role="note" className="hp-alert" style={{ background: '#f3f4f6', border: '1px solid #d5d9e2', color: '#474d5b' }}>
              Trợ lý Hỏi AI hiện đang tắt theo cấu hình máy chủ.
            </div>
          )}
          <div className="hp-chip-group" aria-label="Gợi ý câu hỏi nhanh">
            {QUICK_PROMPTS.map((chip) => (
              <button
                key={chip}
                type="button"
                className="hp-chip"
                disabled={isStreaming || !aiEnabled}
                onClick={() => void submitQuestion(chip)}
              >
                {chip}
              </button>
            ))}
          </div>

          <form
            className="hp-ask-form"
            onSubmit={(e) => {
              e.preventDefault()
              if (!aiEnabled) return
              void submitQuestion(question)
            }}
          >
            <label className="hp-field">
              <span>Câu hỏi của bạn</span>
              <textarea
                ref={inputRef}
                className="hp-textarea"
                rows={3}
                disabled={!aiEnabled}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="VD: Ai chịu trách nhiệm hiệu chỉnh van PV-104 và hạn chót là khi nào?"
              />
            </label>
            <div className="hp-row-actions">
              <button
                type="submit"
                className="hp-btn hp-btn-primary"
                disabled={isStreaming || !aiEnabled || !question.trim()}
              >
                {isStreaming ? (
                  <>
                    <span className="hp-spinner" aria-hidden="true" />
                    Đang trả lời…
                  </>
                ) : (
                  'Gửi câu hỏi'
                )}
              </button>
              {isStreaming && (
                <button
                  type="button"
                  className="hp-btn hp-btn-danger"
                  onClick={stopStreaming}
                >
                  Dừng
                </button>
              )}
            </div>
          </form>

          {error && (
            <div role="alert" className="hp-alert hp-alert-danger">
              {error}
            </div>
          )}

          {(answer || isStreaming) && (
            <section
              className="hp-ai-answer"
              aria-live="polite"
              aria-label="Câu trả lời của AI"
            >
              <div className="hp-ai-answer-label">Trả lời từ AI (kèm mốc giờ)</div>
              <div className="hp-ai-answer-text">
                {answer
                  ? renderWithTimestamps(answer, onJumpToTimestamp)
                  : 'Đang tổng hợp từ bản ghi cuộc họp…'}
              </div>
            </section>
          )}
        </div>
      </aside>
    </div>
  )
}
