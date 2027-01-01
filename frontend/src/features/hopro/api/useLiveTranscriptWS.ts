import { useEffect, useRef, useState } from 'react'
import { getAccessToken } from '@/stores/accessToken'
import { MOCK_TRANSCRIPT_LINES } from './mocks'
import type { TranscriptLine } from './types'

const IS_MOCK_API = import.meta.env.VITE_HOPRO_MOCK_API === 'true'
const WS_BASE_RETRY_MS = 1000
const WS_MAX_RETRY_MS = 30000

export type WsConnectionState =
  | 'connecting'
  | 'connected'
  | 'reconnecting'
  | 'disconnected'
  | 'forbidden'
  | 'error'
  | 'mock'

export function buildTranscriptWsUrl(meetingId: string, token?: string | null): string {
  const origin =
    import.meta.env.VITE_API_BASE_URL ||
    (typeof window !== 'undefined' ? window.location.origin : 'http://localhost')
  const wsOrigin = origin.replace(/^http/, 'ws').replace(/\/$/, '')
  const base = `${wsOrigin}/ws/hopro/meetings/${encodeURIComponent(meetingId)}/live/`
  if (token) {
    return `${base}?token=${encodeURIComponent(token)}`
  }
  return base
}

function segmentPayloadToLine(seg: Record<string, unknown>): TranscriptLine {
  const startMs = typeof seg.start_ms === 'number' ? seg.start_ms : 0
  const totalSec = Math.floor(startMs / 1000)
  const mm = String(Math.floor(totalSec / 60)).padStart(2, '0')
  const ss = String(totalSec % 60).padStart(2, '0')
  const text = String(seg.final_text ?? seg.raw_text ?? '')
  return {
    id: String(seg.id ?? ''),
    speaker_id: String(seg.speaker_id ?? ''),
    speaker_name: String(seg.speaker_name ?? 'Người nói'),
    timestamp: `${mm}:${ss}`,
    start_ms: startMs,
    end_ms: typeof seg.end_ms === 'number' ? seg.end_ms : startMs,
    is_conclusion: Boolean(seg.is_conclusion),
    spans: Array.isArray(seg.spans)
      ? (seg.spans as TranscriptLine['spans'])
      : text
        ? [{ id: `${String(seg.id ?? 'seg')}-0`, text, kind: 'ok' }]
        : [],
    raw_text: String(seg.raw_text ?? text),
  }
}

export function useLiveTranscriptWS(meetingId: string) {
  const [lines, setLines] = useState<TranscriptLine[]>(() =>
    IS_MOCK_API ? MOCK_TRANSCRIPT_LINES : []
  )
  const [connectionState, setConnectionState] = useState<WsConnectionState>(() =>
    IS_MOCK_API ? 'mock' : 'connecting'
  )
  const [meetingStatus, setMeetingStatus] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isForbidden, setIsForbidden] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (IS_MOCK_API) {
      setLines(MOCK_TRANSCRIPT_LINES)
      setConnectionState('mock')
      setError(null)
      setIsForbidden(false)
      return
    }

    if (!meetingId || typeof WebSocket === 'undefined') {
      setConnectionState('error')
      return
    }

    let cancelled = false
    let forbiddenStop = false
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    let retryAttempt = 0

    const connect = () => {
      if (cancelled || forbiddenStop) return
      try {
        const token = getAccessToken()
        const ws = new WebSocket(buildTranscriptWsUrl(meetingId, token))
        wsRef.current = ws

        ws.onopen = () => {
          if (!cancelled) {
            retryAttempt = 0
            setConnectionState('connected')
            setError(null)
            setIsForbidden(false)
          }
        }

        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(String(event.data)) as {
              type?: string
              payload?: Record<string, unknown>
              line?: TranscriptLine
              lines?: TranscriptLine[]
            }

            if (msg.type === 'segment' && msg.payload) {
              const incoming = segmentPayloadToLine(msg.payload)
              setLines((prev) => {
                const idx = prev.findIndex((l) => l.id === incoming.id)
                if (idx >= 0) {
                  const next = [...prev]
                  next[idx] = incoming
                  return next
                }
                return [...prev, incoming]
              })
            } else if (msg.type === 'status' && msg.payload) {
              if (typeof msg.payload.status === 'string') {
                setMeetingStatus(msg.payload.status)
              }
            } else if (msg.type === 'conclusion' && msg.payload) {
              const sourceIds = Array.isArray(msg.payload.source_segment_ids)
                ? msg.payload.source_segment_ids.map(String)
                : []
              const dueDate =
                typeof msg.payload.due_date === 'string'
                  ? msg.payload.due_date
                  : undefined
              if (sourceIds.length > 0) {
                setLines((prev) =>
                  prev.map((l) =>
                    sourceIds.includes(l.id)
                      ? { ...l, is_conclusion: true, conclusion_due_date: dueDate }
                      : l
                  )
                )
              }
            } else if (IS_MOCK_API) {
              if (msg.type === 'snapshot' && Array.isArray(msg.lines)) {
                setLines(msg.lines)
              } else if (msg.type === 'transcript_line' && msg.line) {
                setLines((prev) => {
                  const idx = prev.findIndex((l) => l.id === msg.line!.id)
                  if (idx >= 0) {
                    const next = [...prev]
                    next[idx] = msg.line!
                    return next
                  }
                  return [...prev, msg.line!]
                })
              }
            }
          } catch {
            // Ignore malformed frame
          }
        }

        ws.onerror = () => {
          if (!cancelled && !forbiddenStop) {
            setConnectionState('reconnecting')
          }
        }

        ws.onclose = (event) => {
          if (cancelled) return
          if (event.code === 4403) {
            forbiddenStop = true
            setLines([])
            setIsForbidden(true)
            setError('FORBIDDEN')
            setConnectionState('forbidden')
            return
          }
          const expDelay = Math.min(
            WS_MAX_RETRY_MS,
            WS_BASE_RETRY_MS * 2 ** retryAttempt
          )
          const jitter = Math.floor(Math.random() * 1000)
          retryAttempt += 1
          setConnectionState(retryAttempt > 3 ? 'disconnected' : 'reconnecting')
          retryTimer = setTimeout(connect, expDelay + jitter)
        }
      } catch {
        if (!cancelled && !forbiddenStop) {
          setConnectionState('error')
          setError('WS_CONNECTION_FAILED')
        }
      }
    }

    connect()

    return () => {
      cancelled = true
      if (retryTimer) clearTimeout(retryTimer)
      wsRef.current?.close()
      setConnectionState('disconnected')
    }
  }, [meetingId])

  const appendLocalConclusion = (
    lineId: string,
    assignee: string,
    dueDate: string
  ) => {
    setLines((prev) =>
      prev.map((l) =>
        l.id === lineId
          ? {
              ...l,
              is_conclusion: true,
              conclusion_assignee: assignee,
              conclusion_due_date: dueDate,
            }
          : l
      )
    )
  }

  return {
    lines,
    setLines,
    connectionState,
    meetingStatus,
    error,
    isForbidden,
    appendLocalConclusion,
  }
}
