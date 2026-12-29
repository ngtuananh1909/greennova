export type HoproRole = 'participant' | 'secretary' | 'chair' | 'admin'

export function normalizeRole(role: string | undefined | null): HoproRole {
  const lower = (role ?? '').trim().toLowerCase()
  if (lower === 'admin' || lower === 'secretary' || lower === 'chair' || lower === 'participant') {
    return lower
  }
  return 'participant'
}

export type FontScale = '1.0' | '1.2' | '1.35'

export interface HoproUser {
  id: string
  employee_id: string
  full_name: string
  department: string
  role: HoproRole
  font_scale: FontScale
  avatar_url?: string
  must_change_password: boolean
  voice_enrolled: boolean
  voice_consent_active: boolean
  is_locked: boolean
  failed_attempts?: number
  locked_until?: string | null
  last_login?: string
}

export interface PhoneticGroupStat {
  group_id: number
  code: string
  label: string
  example: string
  probability: number
  measured_count: number
}

export interface VoiceProfile {
  enrolled: boolean
  enrolled_at: string | null
  sentences_completed: number
  round: 1 | 2
  consent_store: boolean
  consent_improve: boolean
  groups: PhoneticGroupStat[]
}

export type MeetingMode = 'in_room' | 'online' | 'hybrid'
export type MeetingStatus =
  | 'scheduled'
  | 'lobby'
  | 'live'
  | 'paused'
  | 'processing'
  | 'draft_ready'
  | 'waiting_sign'
  | 'returned'
  | 'signed'
  | 'cancelled'

export interface MeetingParticipant {
  user_id: string
  employee_id: string
  full_name: string
  department: string
  role_in_meeting: 'chair' | 'secretary' | 'participant'
  recording_consented: boolean
  connection_status: 'connected' | 'disconnected' | 'waiting'
  is_muted: boolean
  is_speaking?: boolean
  hand_raised?: boolean
}

export interface MeetingTerm {
  id: string
  canonical_text: string
  category: string
  phonetic_variants: string[]
  source: 'dictionary' | 'extracted' | 'manual'
}

export interface MeetingDocument {
  id: string
  filename: string
  size_bytes: number
  uploaded_at: string
  extracted_terms_count: number
}

export interface MeetingSummary {
  id: string
  title: string
  scheduled_at: string
  duration_minutes: number
  mode: MeetingMode
  status: MeetingStatus
  chair_name: string
  secretary_name: string
  participants_count: number
  retention_days: 3 | 7 | 14
  retention_deadline: string
  room_code: string
}

export interface MeetingDetail extends MeetingSummary {
  description: string
  participants: MeetingParticipant[]
  documents: MeetingDocument[]
  terms: MeetingTerm[]
  audio_deleted: boolean
  minutes_id?: string
}

export type WordHighlightKind = 'doi' | 'nghi' | 'llm' | 'lech' | 'ok'

export type WordProvenanceSource =
  | 'máy'
  | 'luật số'
  | 'LLM chọn'
  | 'LLM đoán'
  | 'người nói'

export interface WordSpan {
  id: string
  text: string
  kind?: WordHighlightKind
  original_asr?: string
  source?: WordProvenanceSource
  confidence?: number
  candidates?: string[]
  approved?: boolean
  rejected?: boolean
  context_note?: string
}

export interface TranscriptLine {
  id: string
  speaker_id: string
  speaker_name: string
  timestamp: string
  start_ms: number
  end_ms: number
  is_conclusion: boolean
  conclusion_assignee?: string
  conclusion_due_date?: string
  spans: WordSpan[]
  raw_text: string
}

export interface ConclusionItem {
  id: string
  index: number
  content: string
  assignee: string
  due_date: string
  audio_start_ms: number
  audio_end_ms: number
}

export interface PendingWordItem {
  id: string
  meeting_id: string
  meeting_title: string
  sentence_context: string
  target_word: string
  candidates: string[]
  audio_url?: string
  expires_at: string
  expired: boolean
  resolved: boolean
  resolved_value?: string
}

export interface MinutesContentSection {
  title?: string
  heading?: string
  body?: string
  content?: string
}

export interface MinutesContentJson {
  summary?: string
  sections?: MinutesContentSection[]
  conclusions?: ConclusionItem[]
  mismatches?: unknown[]
}

export interface MinutesDocument {
  id: string
  meeting_id: string
  meeting_title: string
  meeting_date?: string
  chair_name?: string
  secretary_name?: string
  status: 'draft' | 'waiting_sign' | 'returned' | 'signed'
  return_reason?: string
  version: number
  audio_deleted: boolean
  header_org?: string
  doc_number?: string
  content_json: MinutesContentJson | string
  conclusions: ConclusionItem[]
  review_spans: (WordSpan & {
    line_id: string
    context_before: string
    context_after: string
    audio_url?: string
  })[]
}

export interface DictionaryTerm {
  id: string
  canonical_text: string
  category: string
  unit?: string
  phonetic_variants: string[]
  learned_readings: string[]
  updated_at: string
}

export interface PendingLearnedReading {
  id: string
  term_id: string
  canonical_text: string
  heard_syllables: string
  hit_count: number
  first_seen_at: string
  last_seen_at: string
}

export interface MeasurementUnit {
  id: string
  symbol: string
  name_vi: string
  spoken_forms: string[]
}

export interface MinutesTemplate {
  id: string
  name: string
  filename: string
  is_active: boolean
  uploaded_at: string
  placeholders: { name: string; valid: boolean; required: boolean }[]
}

export interface RetentionPolicy {
  default_days: 3 | 7 | 14
  allow_secretary_override: boolean
}

export interface AudioDeletionLog {
  id: string
  meeting_id: string
  meeting_title: string
  audio_id: string
  scheduled_at: string
  executed_at: string | null
  outcome: 'deleted' | 'scheduled' | 'failed'
}
