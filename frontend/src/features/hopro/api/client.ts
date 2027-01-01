import { ApiError } from '@/api/ApiError'
import { apiUrl } from '@/api/apiUrl'
import { fetchApi } from '@/api/fetchApi'
import { getAccessToken } from '@/stores/accessToken'
import {
  MOCK_DELETION_LOGS,
  MOCK_DICTIONARY_TERMS,
  MOCK_MEETING_DETAIL,
  MOCK_MEETINGS,
  MOCK_MINUTES,
  MOCK_PENDING_READINGS,
  MOCK_PENDING_WORDS,
  MOCK_RETENTION_POLICY,
  MOCK_TEMPLATES,
  MOCK_UNITS,
  MOCK_USERS,
  MOCK_VOICE_PROFILE,
} from './mocks'
import {
  normalizeRole,
  type AudioDeletionLog,
  type DictionaryTerm,
  type FontScale,
  type HoproRole,
  type HoproUser,
  type MeasurementUnit,
  type MeetingDetail,
  type MeetingMode,
  type MeetingSummary,
  type MinutesDocument,
  type MinutesTemplate,
  type PendingLearnedReading,
  type PendingWordItem,
  type RetentionPolicy,
  type VoiceProfile,
} from './types'

const IS_MOCK_API = import.meta.env.VITE_HOPRO_MOCK_API === 'true'

export interface StructuredApiError {
  status: number
  code: string
  message: string
  detail: unknown
}

export class HoproApiError extends Error implements StructuredApiError {
  status: number
  code: string
  detail: unknown

  constructor(err: StructuredApiError) {
    super(err.message)
    this.name = 'HoproApiError'
    this.status = err.status
    this.code = err.code
    this.detail = err.detail
  }
}

function toStructuredError(status: number, body: unknown): HoproApiError {
  const obj = (body && typeof body === 'object' ? body : {}) as Record<string, unknown>
  const nested =
    obj.error && typeof obj.error === 'object'
      ? (obj.error as Record<string, unknown>)
      : obj
  const code =
    typeof nested.code === 'string' && nested.code
      ? nested.code
      : `HTTP_${status || 500}`
  const message =
    typeof nested.message === 'string' && nested.message
      ? nested.message
      : typeof obj.detail === 'string' && obj.detail
        ? obj.detail
        : `Request failed with status ${status}`
  const detail = nested.details ?? nested.detail ?? obj.detail ?? body ?? null
  return new HoproApiError({ status, code, message, detail })
}

async function requestApi<T>(url: string, options?: RequestInit): Promise<T> {
  try {
    return await fetchApi<T>(url, options)
  } catch (err) {
    if (err instanceof ApiError) {
      throw toStructuredError(err.statusCode, err.body)
    }
    throw new HoproApiError({
      status: 0,
      code: 'NETWORK_ERROR',
      message: err instanceof Error ? err.message : 'Network request failed',
      detail: err,
    })
  }
}

async function runWithMock<T>(
  request: () => Promise<T>,
  mockResponse: () => T
): Promise<T> {
  if (IS_MOCK_API) {
    return mockResponse()
  }
  return request()
}

export interface PaginatedResponse<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

function getCsrfToken(): string | undefined {
  if (typeof document === 'undefined') return undefined
  return document.cookie
    .split(';')
    .filter((cookie) => cookie.trim().startsWith('csrftoken='))
    .map((cookie) => cookie.split('=')[1])
    .pop()
}

export function getAuthHeaders(): Record<string, string> {
  const csrfToken = getCsrfToken()
  const accessToken = getAccessToken()
  return {
    ...(csrfToken ? { 'X-CSRFToken': csrfToken } : {}),
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
  }
}

function unwrapResults<T>(raw: T[] | { results?: T[]; count?: number }): T[] {
  if (Array.isArray(raw)) return raw
  return Array.isArray(raw?.results) ? raw.results : []
}

export function unwrapPaginated<T, R = T>(
  raw: T[] | Partial<PaginatedResponse<T>>,
  mapItem: (item: T) => R = (item) => item as unknown as R
): PaginatedResponse<R> {
  if (Array.isArray(raw)) {
    const results = raw.map(mapItem)
    return {
      count: results.length,
      next: null,
      previous: null,
      results,
    }
  }
  const results = Array.isArray(raw?.results) ? raw.results.map(mapItem) : []
  return {
    count: typeof raw?.count === 'number' ? raw.count : results.length,
    next: typeof raw?.next === 'string' ? raw.next : null,
    previous: typeof raw?.previous === 'string' ? raw.previous : null,
    results,
  }
}

function normalizeUser(raw: Record<string, unknown>): HoproUser {
  const lockedUntil = typeof raw.locked_until === 'string' ? raw.locked_until : null
  const isLockedByAdmin = Boolean(raw.is_locked_by_admin)
  const isCooldownLocked = Boolean(
    lockedUntil && new Date(lockedUntil).getTime() > Date.now()
  )
  return {
    id: String(raw.id ?? raw.user_id ?? ''),
    employee_id: String(raw.employee_id ?? ''),
    full_name: String(raw.full_name ?? ''),
    department: String(raw.department ?? ''),
    role: normalizeRole(typeof raw.role === 'string' ? raw.role : undefined),
    font_scale: (raw.font_scale as FontScale) ?? '1.0',
    avatar_url: typeof raw.avatar_url === 'string' ? raw.avatar_url : '',
    must_change_password: Boolean(raw.must_change_password),
    voice_enrolled: Boolean(raw.voice_enrolled),
    voice_consent_active: Boolean(raw.voice_consent_active),
    is_locked: Boolean(raw.is_locked ?? (isLockedByAdmin || isCooldownLocked)),
    failed_attempts:
      typeof raw.failed_login_count === 'number'
        ? raw.failed_login_count
        : typeof raw.failed_attempts === 'number'
          ? raw.failed_attempts
          : undefined,
    locked_until: lockedUntil,
    last_login: typeof raw.last_login === 'string' ? raw.last_login : undefined,
  }
}

function normalizePendingWord(raw: Record<string, unknown>): PendingWordItem {
  return {
    id: String(raw.id ?? ''),
    meeting_id: String(raw.meeting_id ?? ''),
    meeting_title: String(raw.meeting_title ?? ''),
    sentence_context: String(raw.sentence_context ?? raw.segment_text ?? ''),
    target_word: String(raw.target_word ?? raw.original_word ?? ''),
    candidates: Array.isArray(raw.candidates) ? raw.candidates.map(String) : [],
    audio_url:
      typeof raw.audio_url === 'string'
        ? raw.audio_url
        : typeof raw.audio_id === 'string' && raw.audio_id
          ? apiUrl(`/hopro/audio/${raw.audio_id}/snippet/`)
          : undefined,
    expires_at: String(raw.expires_at ?? ''),
    expired: Boolean(raw.expired),
    resolved: Boolean(raw.resolved),
    resolved_value:
      typeof raw.resolved_value === 'string' ? raw.resolved_value : undefined,
  }
}

function normalizeMinutes(raw: Record<string, unknown>): MinutesDocument {
  const contentJson = raw.content_json
  return {
    id: String(raw.id ?? ''),
    meeting_id: String(raw.meeting_id ?? ''),
    meeting_title: String(raw.meeting_title ?? ''),
    meeting_date:
      typeof raw.meeting_date === 'string'
        ? raw.meeting_date
        : typeof raw.updated_at === 'string'
          ? new Date(raw.updated_at).toLocaleDateString('vi-VN')
          : '',
    chair_name: typeof raw.chair_name === 'string' ? raw.chair_name : '',
    secretary_name: typeof raw.secretary_name === 'string' ? raw.secretary_name : '',
    status: (raw.status as MinutesDocument['status']) ?? 'draft',
    return_reason:
      typeof raw.return_reason === 'string' ? raw.return_reason : undefined,
    version: typeof raw.version === 'number' ? raw.version : 1,
    audio_deleted: Boolean(raw.audio_deleted),
    header_org:
      typeof raw.header_org === 'string'
        ? raw.header_org
        : 'CÔNG TY CỔ PHẦN LỌC HÓA DẦU BÌNH SƠN',
    doc_number: typeof raw.doc_number === 'string' ? raw.doc_number : String(raw.id ?? ''),
    content_json:
      contentJson && typeof contentJson === 'object'
        ? (contentJson as MinutesDocument['content_json'])
        : typeof contentJson === 'string'
          ? contentJson
          : {},
    conclusions: Array.isArray(raw.conclusions)
      ? (raw.conclusions as MinutesDocument['conclusions'])
      : Array.isArray((contentJson as Record<string, unknown> | undefined)?.conclusions)
        ? ((contentJson as Record<string, unknown>).conclusions as MinutesDocument['conclusions'])
        : [],
    review_spans: Array.isArray(raw.review_spans)
      ? (raw.review_spans as MinutesDocument['review_spans'])
      : [],
  }
}

function normalizeMeetingSummary(raw: Record<string, unknown>): MeetingSummary {
  const roomCode = String(raw.room_code ?? raw.room_slug ?? '')
  const participants = Array.isArray(raw.participants) ? raw.participants : []
  return {
    id: String(raw.id ?? ''),
    title: String(raw.title ?? ''),
    scheduled_at: String(raw.scheduled_at ?? ''),
    duration_minutes: typeof raw.duration_minutes === 'number' ? raw.duration_minutes : 60,
    mode: (raw.mode as MeetingMode) ?? 'in_room',
    status: (raw.status as MeetingSummary['status']) ?? 'scheduled',
    chair_name: String(raw.chair_name ?? ''),
    secretary_name: String(raw.secretary_name ?? ''),
    participants_count:
      typeof raw.participants_count === 'number' ? raw.participants_count : participants.length,
    retention_days: (raw.retention_days as 3 | 7 | 14) ?? 7,
    retention_deadline: String(raw.retention_deadline ?? raw.audio_delete_at ?? ''),
    room_code: roomCode,
  }
}

function normalizeMeetingDetail(raw: Record<string, unknown>): MeetingDetail {
  const summary = normalizeMeetingSummary(raw)
  const rawParticipants = Array.isArray(raw.participants)
    ? (raw.participants as Record<string, unknown>[])
    : []
  const rawDocs = Array.isArray(raw.documents)
    ? (raw.documents as Record<string, unknown>[])
    : []
  const rawTerms = Array.isArray(raw.terms)
    ? (raw.terms as Record<string, unknown>[])
    : []
  return {
    ...summary,
    description: typeof raw.description === 'string' ? raw.description : '',
    participants: rawParticipants.map((p) => ({
      user_id: String(p.user_id ?? ''),
      employee_id: String(p.employee_id ?? ''),
      full_name: String(p.full_name ?? ''),
      department: String(p.department ?? ''),
      role_in_meeting: (p.role_in_meeting ?? p.meeting_role ?? 'participant') as
        | 'chair'
        | 'secretary'
        | 'participant',
      recording_consented: Boolean(p.recording_consented ?? p.has_consented),
      connection_status:
        (p.connection_status as 'connected' | 'disconnected' | 'waiting') ?? 'waiting',
      is_muted: Boolean(p.is_muted),
    })),
    documents: rawDocs.map((d) => ({
      id: String(d.id ?? ''),
      filename: String(d.filename ?? d.original_name ?? ''),
      size_bytes: typeof d.size_bytes === 'number' ? d.size_bytes : 0,
      uploaded_at: String(d.uploaded_at ?? d.created_at ?? ''),
      extracted_terms_count:
        typeof d.extracted_terms_count === 'number'
          ? d.extracted_terms_count
          : Array.isArray(d.extracted_terms)
            ? d.extracted_terms.length
            : 0,
    })),
    terms: rawTerms.map((t) => ({
      id: String(t.id ?? ''),
      canonical_text: String(t.canonical_text ?? ''),
      category: String(t.category ?? 'letter_acronym'),
      phonetic_variants: Array.isArray(t.phonetic_variants)
        ? t.phonetic_variants.map(String)
        : Array.isArray(t.readings)
          ? t.readings.map(String)
          : [],
      source: (t.source as 'dictionary' | 'extracted' | 'manual') ?? 'manual',
    })),
    audio_deleted: Boolean(raw.audio_deleted),
    minutes_id: typeof raw.minutes_id === 'string' ? raw.minutes_id : undefined,
  }
}

export const hoproApi = {
  // E01: Auth & Account
  loginWithEmployeeId: async (employeeId: string, password: string) =>
    runWithMock<{ user: HoproUser; access_token?: string }>(
      async () => {
        const res = await requestApi<{
          user: Record<string, unknown>
          role?: string
          must_change_password?: boolean
          font_scale?: FontScale
        }>('/hopro/auth/login/', {
          method: 'POST',
          body: JSON.stringify({ employee_id: employeeId, password }),
        })
        return {
          user: normalizeUser(res.user),
        }
      },
      () => {
        const found =
          MOCK_USERS.find(
            (u) => u.employee_id.toUpperCase() === employeeId.toUpperCase()
          ) ?? MOCK_USERS[2]
        if (password === 'wrong') {
          throw new HoproApiError({
            status: 401,
            code: 'INVALID_CREDENTIALS',
            message: 'Invalid employee ID or password.',
            detail: null,
          })
        }
        return { user: found, access_token: 'mock-hopro-token' }
      }
    ),

  getMe: async () =>
    runWithMock<HoproUser>(
      async () => {
        const res = await requestApi<Record<string, unknown>>('/hopro/auth/me/')
        return normalizeUser(res)
      },
      () => MOCK_USERS[2]
    ),

  logout: async () =>
    runWithMock<{ ok: boolean }>(
      async () => {
        await requestApi('/hopro/auth/logout/', { method: 'POST' })
        return { ok: true }
      },
      () => ({ ok: true })
    ),

  changePassword: async (currentPassword: string, newPassword: string) =>
    runWithMock<{ must_change_password: boolean }>(
      () =>
        requestApi('/hopro/auth/change-password/', {
          method: 'POST',
          body: JSON.stringify({
            current_password: currentPassword,
            new_password: newPassword,
          }),
        }),
      () => ({ must_change_password: false })
    ),

  updateFontScale: async (fontScale: FontScale) =>
    runWithMock<{ font_scale: FontScale }>(
      () =>
        requestApi('/hopro/me/preferences/', {
          method: 'PATCH',
          body: JSON.stringify({ font_scale: fontScale }),
        }),
      () => ({ font_scale: fontScale })
    ),

  updateAvatar: async (avatarUrl: string) =>
    runWithMock<{ avatar_url: string }>(
      () =>
        requestApi('/hopro/me/avatar/', {
          method: 'PATCH',
          body: JSON.stringify({ avatar_url: avatarUrl }),
        }),
      () => ({ avatar_url: avatarUrl })
    ),

  removeAvatar: async () =>
    runWithMock<{ avatar_url: string }>(
      () => requestApi('/hopro/me/avatar/', { method: 'DELETE' }),
      () => ({ avatar_url: '' })
    ),

  listAccounts: async () =>
    runWithMock<HoproUser[]>(
      async () => {
        const res = await requestApi<
          Record<string, unknown>[] | { results?: Record<string, unknown>[]; count?: number }
        >('/hopro/admin/accounts/')
        return unwrapResults(res).map(normalizeUser)
      },
      () => [...MOCK_USERS]
    ),

  listParticipantsDirectory: async (query?: string) =>
    runWithMock<HoproUser[]>(
      async () => {
        const qs = query?.trim() ? `?q=${encodeURIComponent(query.trim())}` : ''
        const res = await requestApi<
          Record<string, unknown>[] | { results?: Record<string, unknown>[] }
        >(`/hopro/participants-directory/${qs}`)
        return unwrapResults(res).map(normalizeUser)
      },
      () => MOCK_USERS.filter((u) => u.role !== 'admin')
    ),

  createAccount: async (payload: {
    employee_id: string
    full_name: string
    department: string
    role: HoproRole
  }) =>
    runWithMock<{ user: HoproUser; temporary_password: string }>(
      async () => {
        const res = await requestApi<
          Record<string, unknown> & { temp_password?: string }
        >('/hopro/admin/accounts/', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
        return {
          user: normalizeUser(res),
          temporary_password: String(res.temp_password ?? ''),
        }
      },
      () => ({
        user: {
          id: `u-${Date.now()}`,
          ...payload,
          font_scale: '1.0',
          must_change_password: true,
          voice_enrolled: false,
          voice_consent_active: false,
          is_locked: false,
        },
        temporary_password: 'Bsr@2027Temp',
      })
    ),

  toggleAccountLock: async (userId: string, lock: boolean) =>
    runWithMock<{ is_locked: boolean }>(
      async () => {
        const res = await requestApi<Record<string, unknown>>(
          `/hopro/admin/accounts/${userId}/`,
          {
            method: 'PATCH',
            body: JSON.stringify(
              lock
                ? { is_locked_by_admin: true }
                : { is_locked_by_admin: false, unlock: true }
            ),
          }
        )
        return { is_locked: normalizeUser(res).is_locked }
      },
      () => ({ is_locked: lock })
    ),

  // E02: Voice Consent & Enrollment
  getVoiceProfile: async () =>
    runWithMock<VoiceProfile>(
      async () => {
        const res = await requestApi<Record<string, unknown>>('/hopro/me/voice-profile/')
        const groups = Array.isArray(res.groups)
          ? (res.groups as Record<string, unknown>[]).map((g) => ({
              group_id: Number(g.group_id ?? 0),
              code: `QN-${String(g.group_id ?? 0).padStart(2, '0')}`,
              label: String(g.label ?? g.name ?? ''),
              example: Array.isArray(g.examples)
                ? g.examples.join(' / ')
                : String(g.example ?? ''),
              probability: Number(g.probability ?? 0.5),
              measured_count: Number(g.measured_count ?? 0),
            }))
          : []
        return {
          enrolled: Boolean(res.enrolled),
          enrolled_at:
            typeof res.enrolled_at === 'string' ? res.enrolled_at : null,
          sentences_completed:
            typeof res.sentences_completed === 'number'
              ? res.sentences_completed
              : groups.reduce((acc, g) => acc + (g.measured_count > 0 ? 1 : 0), 0),
          round: res.round === 2 ? 2 : 1,
          consent_store: Boolean(res.consent_store ?? res.enrolled),
          consent_improve: Boolean(res.consent_improve),
          groups,
        }
      },
      () => ({ ...MOCK_VOICE_PROFILE })
    ),

  submitVoiceConsent: async (consentStore: boolean, consentImprove: boolean) =>
    runWithMock<{ ok: boolean }>(
      async () => {
        await requestApi('/hopro/me/consents/', {
          method: 'POST',
          body: JSON.stringify({
            purpose: 'voice_profile',
            granted: consentStore,
          }),
        })
        await requestApi('/hopro/me/consents/', {
          method: 'POST',
          body: JSON.stringify({
            purpose: 'model_improvement',
            granted: consentImprove,
          }),
        })
        return { ok: true }
      },
      () => ({ ok: true })
    ),

  deleteVoiceProfile: async () =>
    runWithMock<{ deleted: boolean; withdrawn_at?: string }>(
      () => requestApi('/hopro/me/voice-profile/', { method: 'DELETE' }),
      () => ({ deleted: true })
    ),

  // E03 & E04: Meetings
  listMeetings: async () =>
    runWithMock<MeetingSummary[]>(
      async () => {
        const res = await requestApi<
          Record<string, unknown>[] | { results?: Record<string, unknown>[]; count?: number }
        >('/hopro/meetings/')
        return unwrapResults(res).map(normalizeMeetingSummary)
      },
      () => [...MOCK_MEETINGS]
    ),

  getMeeting: async (id: string) =>
    runWithMock<MeetingDetail>(
      async () => {
        const res = await requestApi<Record<string, unknown>>(`/hopro/meetings/${id}/`)
        return normalizeMeetingDetail(res)
      },
      () => ({
        ...MOCK_MEETING_DETAIL,
        id,
        title:
          MOCK_MEETINGS.find((m) => m.id === id || m.room_code === id)?.title ??
          MOCK_MEETING_DETAIL.title,
      })
    ),

  getMeetingTranscript: async (meetingRef: string) =>
    runWithMock<{
      meeting_id: string
      segments: Array<{
        id: string
        speaker_name: string
        raw_text: string
        final_text: string
        start_ms: number
      }>
    }>(
      () => requestApi(`/hopro/meetings/${meetingRef}/transcript/`),
      () => ({ meeting_id: meetingRef, segments: [] })
    ),

  createMeeting: async (payload: {
    title: string
    scheduled_at: string
    mode: MeetingMode
    retention_days: 3 | 7 | 14
    chair_id?: string
    secretary_id?: string
    participant_ids: string[]
    terms: string[]
  }) =>
    runWithMock<MeetingDetail>(
      async () => {
        const res = await requestApi<Record<string, unknown>>('/hopro/meetings/', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
        return normalizeMeetingDetail(res)
      },
      () => ({
        ...MOCK_MEETING_DETAIL,
        id: `mtg-${Date.now()}`,
        title: payload.title,
        scheduled_at: payload.scheduled_at,
        mode: payload.mode,
        retention_days: payload.retention_days,
        status: 'scheduled',
      })
    ),

  uploadMeetingDocument: async (meetingId: string, file: File) => {
    if (IS_MOCK_API) {
      return {
        extracted_terms: ['RFCC', 'PV-104', 'H2S', 'Dung Quất', 'TA5'],
      }
    }
    const form = new FormData()
    form.append('file', file)
    // Leave Content-Type unset so the browser sets multipart/form-data boundary
    const res = await fetch(apiUrl(`/hopro/meetings/${meetingId}/documents/`), {
      method: 'POST',
      body: form,
      credentials: 'include',
      headers: getAuthHeaders(),
    })
    const contentType = res.headers.get('content-type') ?? ''
    const body = contentType.includes('application/json')
      ? await res.json()
      : null
    if (!res.ok) {
      throw toStructuredError(res.status, body)
    }
    return body as { extracted_terms: string[] }
  },

  submitRecordingConsent: async (meetingId: string, granted: boolean) =>
    runWithMock<{ has_consented: boolean; consented_at?: string }>(
      () =>
        requestApi(`/hopro/meetings/${meetingId}/consent/`, {
          method: 'POST',
          body: JSON.stringify({ granted }),
        }),
      () => ({ has_consented: granted })
    ),

  controlMeetingRecording: async (
    meetingId: string,
    action: 'start' | 'pause' | 'resume' | 'end'
  ) =>
    runWithMock<{ status: string }>(
      () =>
        requestApi(`/hopro/meetings/${meetingId}/${action}/`, {
          method: 'POST',
        }),
      () => ({ status: action })
    ),

  // E06: Pending Words
  listPendingWords: async () =>
    runWithMock<PendingWordItem[]>(
      async () => {
        const res = await requestApi<
          | Record<string, unknown>[]
          | { items?: Record<string, unknown>[]; expired_count?: number }
        >('/hopro/me/pending-words/')
        const items = Array.isArray(res) ? res : (res.items ?? [])
        return items.map(normalizePendingWord)
      },
      () => [...MOCK_PENDING_WORDS]
    ),

  resolvePendingWord: async (wordId: string, chosenWord: string) =>
    runWithMock<{ ok: boolean }>(
      () =>
        requestApi(`/hopro/marked-words/${wordId}/resolve/`, {
          method: 'POST',
          body: JSON.stringify({ chosen_word: chosenWord }),
        }),
      () => ({ ok: true })
    ),

  // E07: Minutes & Signing
  listMinutes: async () =>
    runWithMock<MinutesDocument[]>(
      async () => {
        const res = await requestApi<
          | Record<string, unknown>[]
          | { results?: Record<string, unknown>[]; count?: number }
        >('/hopro/minutes/')
        return unwrapResults(res).map(normalizeMinutes)
      },
      () => [...MOCK_MINUTES]
    ),

  getMinutes: async (id: string) =>
    runWithMock<MinutesDocument>(
      async () => {
        const res = await requestApi<Record<string, unknown>>(
          `/hopro/minutes/${id}/`
        )
        return normalizeMinutes(res)
      },
      () => MOCK_MINUTES.find((m) => m.id === id) ?? MOCK_MINUTES[0]
    ),

  decideLlmSpan: async (
    minutesId: string,
    spanId: string,
    decision: 'approve' | 'reject' | 'edit',
    customText?: string,
    version?: number
  ) =>
    runWithMock<MinutesDocument | { ok: boolean }>(
      async () => {
        let resolvedVersion = version
        if (resolvedVersion === undefined) {
          const current = await requestApi<{ version: number }>(
            `/hopro/minutes/${minutesId}/`
          )
          resolvedVersion = current.version
        }
        const res = await requestApi<Record<string, unknown>>(
          `/hopro/minutes/${minutesId}/`,
          {
            method: 'PATCH',
            body: JSON.stringify({
              version: resolvedVersion,
              llm_guess_decisions: [
                {
                  marked_word_id: spanId,
                  decision: decision === 'edit' ? 'approve' : decision,
                  ...(customText ? { custom_word: customText } : {}),
                },
              ],
            }),
          }
        )
        return normalizeMinutes(res)
      },
      () => ({ ok: true })
    ),

  sendMinutesForSigning: async (minutesId: string) =>
    runWithMock<{ status: string }>(
      () =>
        requestApi(`/hopro/minutes/${minutesId}/approve/`, {
          method: 'POST',
        }),
      () => ({ status: 'waiting_sign' })
    ),

  signMinutes: async (minutesId: string) =>
    runWithMock<{ status: string }>(
      () =>
        requestApi(`/hopro/minutes/${minutesId}/sign/`, {
          method: 'POST',
        }),
      () => ({ status: 'signed' })
    ),

  returnMinutes: async (minutesId: string, reason: string) =>
    runWithMock<{ status: string }>(
      () =>
        requestApi(`/hopro/minutes/${minutesId}/return/`, {
          method: 'POST',
          body: JSON.stringify({ reason }),
        }),
      () => ({ status: 'returned' })
    ),

  getMinutesExportUrl: (minutesId: string, format: 'docx' | 'pdf') =>
    apiUrl(`/hopro/minutes/${minutesId}/export/?format=${format}`),

  // E08: Admin Governance (no /admin/ prefix for terms, units, templates)
  listDictionaryTerms: async () =>
    runWithMock<DictionaryTerm[]>(
      async () => {
        const res = await requestApi<
          DictionaryTerm[] | { results?: DictionaryTerm[]; count?: number }
        >('/hopro/terms/')
        return unwrapResults(res)
      },
      () => [...MOCK_DICTIONARY_TERMS]
    ),

  createDictionaryTerm: async (payload: {
    canonical_text: string
    category?: string
  }) =>
    runWithMock<DictionaryTerm>(
      () =>
        requestApi('/hopro/terms/', {
          method: 'POST',
          body: JSON.stringify(payload),
        }),
      () => ({
        id: `dt-${Date.now()}`,
        canonical_text: payload.canonical_text,
        category: payload.category ?? 'letter_acronym',
        phonetic_variants: [],
        learned_readings: [],
        updated_at: new Date().toISOString(),
      })
    ),

  deleteDictionaryTerm: async (termId: string) =>
    runWithMock<{ id: string; deleted: boolean }>(
      () => requestApi(`/hopro/terms/${termId}/`, { method: 'DELETE' }),
      () => ({ id: termId, deleted: true })
    ),

  restoreDictionaryTerm: async (termId: string) =>
    runWithMock<DictionaryTerm>(
      () => requestApi(`/hopro/terms/${termId}/restore/`, { method: 'POST' }),
      () => ({
        id: termId,
        canonical_text: 'Restored',
        category: 'letter_acronym',
        phonetic_variants: [],
        learned_readings: [],
        updated_at: new Date().toISOString(),
      })
    ),

  listPendingReadings: async () =>
    runWithMock<PendingLearnedReading[]>(
      async () => {
        const res = await requestApi<
          | Record<string, unknown>[]
          | { results?: Record<string, unknown>[]; count?: number }
        >('/hopro/terms/pending/')
        return unwrapResults(res).map((r) => ({
          id: String(r.id ?? ''),
          term_id: String(r.term_id ?? ''),
          canonical_text: String(r.canonical_text ?? r.term ?? ''),
          heard_syllables: String(r.heard_syllables ?? ''),
          hit_count: Number(r.hit_count ?? 0),
          first_seen_at: String(r.first_seen_at ?? r.created_at ?? ''),
          last_seen_at: String(r.last_seen_at ?? r.updated_at ?? ''),
        }))
      },
      () => [...MOCK_PENDING_READINGS]
    ),

  decidePendingReading: async (id: string, action: 'approve' | 'reject') =>
    runWithMock<{ id?: string; status: string }>(
      () =>
        requestApi(`/hopro/terms/pending/${id}/${action}/`, {
          method: 'POST',
        }),
      () => ({ status: action === 'approve' ? 'approved' : 'rejected' })
    ),

  listUnits: async () =>
    runWithMock<MeasurementUnit[]>(
      async () => {
        const res = await requestApi<
          MeasurementUnit[] | { results?: MeasurementUnit[]; count?: number }
        >('/hopro/units/')
        return unwrapResults(res)
      },
      () => [...MOCK_UNITS]
    ),

  listTemplates: async () =>
    runWithMock<MinutesTemplate[]>(
      async () => {
        const res = await requestApi<
          MinutesTemplate[] | { results?: MinutesTemplate[]; count?: number }
        >('/hopro/templates/')
        return unwrapResults(res)
      },
      () => [...MOCK_TEMPLATES]
    ),

  getRetentionPolicy: async () =>
    runWithMock<{ policy: RetentionPolicy; logs: AudioDeletionLog[] }>(
      async () => {
        const [rawPolicy, rawLogs] = await Promise.all([
          requestApi<{
            default_retention_days?: 3 | 7 | 14
            default_days?: 3 | 7 | 14
            allow_secretary_override?: boolean
          }>('/hopro/settings/retention/'),
          requestApi<
            | AudioDeletionLog[]
            | { results?: AudioDeletionLog[]; count?: number }
          >('/hopro/admin/audio-deletion-logs/'),
        ])
        return {
          policy: {
            default_days:
              rawPolicy.default_days ?? rawPolicy.default_retention_days ?? 7,
            allow_secretary_override: Boolean(
              rawPolicy.allow_secretary_override
            ),
          },
          logs: unwrapResults(rawLogs),
        }
      },
      () => ({
        policy: { ...MOCK_RETENTION_POLICY },
        logs: [...MOCK_DELETION_LOGS],
      })
    ),
}
