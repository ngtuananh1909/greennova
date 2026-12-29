# System Architecture Outline — HopRo (BSR05)

- **Project:** HopRo (`hopro-bsr05`)
- **Version:** 1.0 (Stage A — Architecture Baseline)
- **Date:** 2026-12-29
- **Monorepo:** `greennova` (extending `suitenumerique/meet` v1.42.0, branch `main` @ `b8e651fd`)

---

## 1. Architectural Principles & Preservation Contract

1. **Zero-Destruction Extension of `suitenumerique/meet` v1.42.0:**
   - All existing Django apps (`core`), models (`User`, `Room`, `Resource`, `ResourceAccess`, `Recording`, `RecordingAccess`, `Application`), URLs (`/api/v1.0/rooms/...`, `/api/v1.0/recordings/...`, `/external-api/...`), OIDC login, LiveKit webhooks, E2EE guards, `src/agents`, and `src/summary` v2 endpoints remain **100% intact**.
   - All new HopRo domain logic lives in a dedicated additive Django app (`src/backend/hopro/`), mounted under `/api/v1.0/hopro/` and `WS /ws/hopro/`, with foreign-key links to `core.User` and `core.Room`.
2. **On-Premises & Air-Gapped Ready:**
   - Every runtime dependency (PostgreSQL 16, Redis 5, Garage S3, Keycloak, LiveKit SFU/Egress, Celery, local web fonts `Be Vietnam Pro` & `Tinos`, and local AI inference containers) runs inside BSR's private network with zero internet access.
3. **Pluggable AI/LLM Adapter Boundary (`HOPRO_AI_MODE=mock|live`):**
   - Backend, LiveKit Agents, and Summary Service never couple directly to unbuilt model servers. Every AI capability is hidden behind a typed Python Protocol/ABC adapter with a deterministic `mock` implementation for MVP and a `live` HTTP/gRPC/ONNX implementation that AI Engineer `hoang` activates via environment variables without touching Django views, DB migrations, or React components.
4. **Privacy-by-Design & Content-Free Logging:**
   - Encrypted audio storage (`Garage S3` / SSE), hourly deletion independent of signing status, strict Admin content isolation, and structured logging scrubbers that never emit speech or transcript payloads.

---

## 2. High-Level Monorepo Component Topology

```mermaid
flowchart LR
    subgraph Client["Client Browsers (Mobile 390px + Desktop 1440px)"]
        FE["React 18 + TS + Panda CSS (hopro.css tokens) + LiveKit Client"]
    end

    subgraph Ingress["Nginx Reverse Proxy (On-Prem)"]
        NGX["Nginx (API / WS / Media-Auth / Keycloak)"]
    end

    subgraph CoreBE["Django 6.1 + DRF (src/backend)"]
        MEET["Existing core app (OIDC, Rooms, Recordings, LiveKit Webhooks, E2EE)"]
        HOPRO["New hopro app (Dual Auth, RBAC, Enrollment, Meetings, Terms, Minutes, Retention)"]
        CELERY_BE["Backend Celery + Beat (Doc Parse, Hourly Audio Deletion, 24h Escalation)"]
    end

    subgraph Realtime["LiveKit Media & Agents (src/agents)"]
        LK["LiveKit SFU + Egress"]
        AGT["hopro_transcriber.py (extends multi_user_transcriber + ±300ms Dedup + ASR/Phonetic/5-Detector Adapter)"]
        META["metadata_collector.py (preserved)"]
    end

    subgraph PostAI["Post-Meeting AI Service (src/summary)"]
        SUM_API["FastAPI (existing v2 preserved + /api/v2/hopro/*)"]
        SUM_W["Celery Workers (luật số Normalizer + Constrained LLM Adapter + Minutes Draft & Cross-Check)"]
    end

    subgraph Data["On-Prem Data Stores"]
        PG["PostgreSQL 16 (core_* + hopro_* tables)"]
        RD["Redis 5 (Celery Broker, WS Channels, Lockout Cache)"]
        S3["Garage S3 (Encrypted Audio, Meeting Docs, Templates, Exports)"]
        KC["Keycloak OIDC (preserved)"]
    end

    FE --> NGX
    FE <--> LK
    NGX --> MEET
    NGX --> HOPRO
    NGX --> KC
    HOPRO --> PG
    HOPRO --> RD
    HOPRO --> S3
    MEET --> PG
    LK <--> AGT
    LK <--> META
    AGT --> HOPRO
    HOPRO --> SUM_API
    SUM_API --> SUM_W
    SUM_W --> S3
    SUM_W --> HOPRO
    CELERY_BE --> PG
    CELERY_BE --> S3
```

---

## 3. Dual Authentication & 4-Role RBAC Architecture

### 3.1 Dual Authentication Flow
- **Existing OIDC (`mozilla-django-oidc`):** Preserved at existing `/api/v1.0/authenticate/` and `/api/v1.0/callback/`. On first OIDC login, a `HoproUserProfile` is auto-provisioned with `role='participant'`, `auth_source='oidc'`.
- **New Employee ID + Password (`/api/v1.0/hopro/auth/login/`):**
  - Looks up `HoproUserProfile(employee_id=...)` linked 1-to-1 with `core.User`.
  - Checks Redis/DB lockout key `hopro:lockout:{employee_id}` (`failed_attempts >= 5` → `423 Locked` with `locked_until` = `now + 15m`).
  - Verifies Django password hash (`check_password`); on success clears failure counter, establishes standard Django session (same session cookie used by `suitenumerique/meet` so LiveKit/room APIs work seamlessly), and returns `{user, must_change_password, role, font_scale}`.
  - Middleware `ForcePasswordChangeMiddleware` blocks all `/api/v1.0/hopro/*` routes (except `/auth/change-password/` and `/auth/logout/`) while `must_change_password=True`.

### 3.2 4-Role RBAC & Admin Content Isolation
- Roles stored on `HoproUserProfile.role`: `participant`, `secretary`, `chair`, `admin`.
- Custom DRF permission classes in `src/backend/hopro/permissions.py`:
  - `IsHoproAdmin` (Admin-only config/account/glossary/template/retention endpoints).
  - `IsMeetingCreatorRole` (`secretary` or `chair`).
  - `IsMeetingSecretary` (assigned `cuoc_hop.secretary_id == request.user.id`).
  - `IsMeetingChair` (assigned `cuoc_hop.chair_id == request.user.id`).
  - `HasMeetingContentAccess` (checks explicit membership in `nguoi_tham_du`, `secretary_id`, or `chair_id`; **explicitly rejects `admin` role unless explicitly listed as a meeting participant**, returning `403 ADMIN_CONTENT_ISOLATION`).
  - `HasRecordingConsent` (verifies `nguoi_tham_du.has_consented=True` and active `dong_y` row before granting LiveKit publish token).

---

## 4. Database Schema Design (`hopro_*` Tables in PostgreSQL 16)

All 14 tables from `docs/...md:650-667` plus 5 essential governance/auth tables (19 additive tables total, zero destructive alterations to `core_*` tables):

| # | Table (`docs/...md` name) | Django Model (`hopro`) | Key Columns & Constraints | Retention / Deletion |
|---|---|---|---|---|
| 1 | `nguoi_dung` (extends `core.User`) | `HoproUserProfile` | `user` (1:1 `core.User`), `employee_id` (unique, nullable for OIDC), `department`, `role` (`participant\|secretary\|chair\|admin`), `font_scale` (`1.0\|1.2\|1.35`), `must_change_password`, `failed_login_count`, `locked_until`, `is_locked_by_admin` | On account closure |
| 2 | `dong_y` | `ConsentRecord` | `id`, `user`, `meeting` (nullable FK), `purpose` (`voice_profile\|model_improvement\|meeting_recording`), `consent_version`, `consent_text_hash`, `granted_at`, `withdrawn_at` (nullable), `client_meta` (no PII speech) | Retained per NĐ 356/2025 |
| 3 | `ho_so_giong` | `VoiceProfileGroup` | `user`, `group_id` (1..13, unique with `user`), `merged_count`, `measured_count`, `probability` (computed `(merged+0.5)/(measured+1)`), `updated_at` | Hard-deleted immediately on consent withdrawal |
| 4 | `cuoc_hop` | `HoproMeeting` | `id`, `room` (1:1 `core.Room`), `title`, `mode` (`in_room\|online\|hybrid`), `scheduled_at`, `chair`, `secretary`, `status` (`scheduled\|live\|paused\|processing\|draft\|waiting_sign\|returned\|signed\|cancelled`), `retention_days`, `audio_delete_at`, `created_at` | Per retention policy |
| 5 | `nguoi_tham_du` | `MeetingParticipant` | `meeting`, `user` (unique pair), `meeting_role` (`participant\|secretary\|chair`), `has_consented`, `consented_at`, `is_remote_playback_device` | Cascade with `cuoc_hop` |
| 6 | `tai_lieu` | `MeetingDocument` | `id`, `meeting`, `file_key` (S3), `original_name`, `mime_type`, `size_bytes` (≤20MB), `extracted_terms` (JSONB), `uploaded_by`, `created_at` | Cascade with `cuoc_hop` |
| 7 | `am_thanh` | `MeetingAudio` | `id`, `meeting`, `user`, `file_key` (S3 encrypted), `duration_ms`, `size_bytes`, `delete_at`, `deleted_at` (nullable), `status` (`active\|deleted\|delete_failed`) | **Hard-deleted at `delete_at` regardless of signing** |
| 8 | `doan` | `TranscriptSegment` | `id`, `meeting`, `speaker`, `start_ms`, `end_ms`, `snr_db`, `is_overlap`, `nbest_hypotheses` (JSONB, max 8), `raw_text`, `final_text`, `audio_ref` (FK `MeetingAudio`, SET NULL on delete) | Cascade with `cuoc_hop` |
| 9 | `doan_dac_biet` | `SpecialSpan` | `id`, `segment`, `char_start`, `char_end`, `span_types` (JSONB array of D1–D5 types), `signals` (JSONB), `score`, `resolution_text`, `resolved_by` (`machine\|rule\|llm\|speaker\|secretary`) | Cascade with `cuoc_hop` |
| 10 | `tu_danh_dau` | `MarkedWord` | `id`, `segment`, `char_start`, `char_end`, `original_word`, `replacement_word`, `candidates` (JSONB, max 3 + near terms), `phonetic_group_id` (nullable 1..13), `delta_score`, `status` (`changed\|uncertain\|llm_guess\|confirmed\|rejected`), `changed_by` (`machine\|rule\|llm\|speaker\|secretary`), `assigned_to_speaker`, `expires_at` (24h TTL) | Cascade with `cuoc_hop` |
| 11 | `ket_luan` | `MeetingConclusion` | `id`, `meeting`, `content`, `assignee` (nullable FK `User`), `due_date` (nullable), `source_segment_ids` (JSONB array, `len >= 1` enforced), `created_by`, `order_index` | Cascade with `bien_ban` |
| 12 | `bien_ban` | `MeetingMinutes` | `id`, `meeting`, `version` (int, optimistic lock), `status` (`draft\|reviewed\|waiting_sign\|returned\|signed`), `content_json` (structured sections + cross-check mismatches), `has_watermark` (bool, true until approved), `approved_by`, `approved_at`, `signed_by`, `signed_at`, `content_sha256`, `return_reason`, `template` (FK `MinutesTemplate`), `docx_key`, `pdf_key` | Per retention policy |
| 13 | `thuat_ngu` | `TerminologyEntry` | `id`, `category` (`letter_acronym\|vi_acronym\|english\|proper_noun`), `canonical_text` (unique CI), `vi_readings` (JSONB), `en_readings` (JSONB), `full_phrase`, `learned_readings` (JSONB), `source`, `created_by`, `deleted_at` (soft-delete for undo toast) | Admin managed |
| 14 | `cach_doc_hoc_duoc` | `PendingLearnedReading` | `id`, `term` (FK `TerminologyEntry`), `heard_syllables` (text-only, NO audio), `hit_count`, `status` (`pending\|approved\|rejected`), `reviewed_by`, `reviewed_at` | Deleted on reject or term delete |
| 15 | *(new)* `don_vi_do` | `MeasurementUnit` | `id`, `symbol`, `spoken_forms` (JSONB), `is_active` | Admin managed |
| 16 | *(new)* `mau_bien_ban` | `MinutesTemplate` | `id`, `name`, `file_key` (S3 `.docx`), `placeholders_valid` (bool), `validation_report` (JSONB), `is_active`, `uploaded_by` | Admin managed |
| 17 | *(new)* `cau_hinh_luu_tru` | `RetentionPolicy` | Singleton: `default_retention_days` (`3\|7\|14`), `allow_secretary_override` (bool), `updated_by`, `updated_at` | Persistent config |
| 18 | *(new)* `nhat_ky_xoa_am_thanh` | `AudioDeletionAudit` | `id`, `meeting_id`, `audio_id`, `file_key`, `scheduled_delete_at`, `executed_at`, `outcome` (`deleted\|failed`), `error_code` (content-free) | Immutable audit log |
| 19 | *(new)* `thu_muc_thu_tu_hop` | `MeetingTermOverride` | `meeting`, `canonical_text`, `category`, `readings` (JSONB), `source` (`global\|extracted\|manual`) | Cascade with `cuoc_hop` |

---

## 5. Pluggable AI / LLM Adapter Contracts (`HOPRO_AI_MODE=mock|live`)

All adapters live in `src/backend/hopro/ai_adapters/` (and mirrored client contracts in `src/agents/hopro_adapters/` and `src/summary/summary/hopro/`).

| Adapter Interface | Responsibility | `mock` Mode Behavior (MVP) | `live` Mode Target (Wired by `hoang`) |
|---|---|---|---|
| `EnrollmentScorerAdapter` | Given sentence ID + WAV audio, scores target words for phonetic merger. | Deterministic hash/preset scorer returning realistic merged/unmerged counts so Round 1 → Round 2 adaptive flow and `p` formula execute end-to-end. | Forced-alignment / Gipformer 1.5 acoustic comparison on target words. |
| `LiveASRAdapter` | Consumes Silero VAD 15–20s track chunks + per-speaker hotwords; outputs 8-best hypotheses + SNR. | Emits scripted Vietnamese BSR meeting segments (including `"e-rờ ép xê xê"`, `"họp cúi tháng"`, `"sắt đao"`, `"chín mươi lăm phần trăm"`, `"hai tỷ tám"`) with 8-best hypotheses. | Gipformer 1.5 68M RNN-T via `sherpa-onnx` (or fallback 8-best rescoring). |
| `PhoneticScorerAdapter` | Computes `Δ = [ln P(S1) − ln P(S0)] + λ ln p`, applies `0.2 / 0.6` thresholds & guardrails. | Implements exact mathematical formula using lightweight in-memory n-gram table + speaker `ho_so_giong` so `đã đổi` / `còn nghi` / ignore branches are 100% real. | Blended VNTC + meeting-document trigram LM. |
| `PostASRDetectorAdapter` | Runs D1–D5 detectors and merges overlapping spans into `doan_dac_biet`. | Real deterministic implementations for D1 (fuzzy term), D2 (letter names), D3 (8-best disagreement), D5 (numbers/units), and fixture-backed LM score for D4 (`english_or_proper_noun`). | Production trigram LM perplexity threshold for D4 + tuned D1–D5 thresholds. |
| `ConstrainedLLMReviewAdapter` | Evaluates ONLY marked spans + uncertain words (±2 sentences + terms). Strict JSON output: `{span_id, action: "select"\|"keep"\|"guess", word, rationale}`. | Deterministic mock returning realistic mix of `select` (`đã đổi`), `keep`, `guess` (`LLM đoán`), plus a configurable test hook to simulate out-of-list hallucination and timeout fallback. | Local `Qwen3.5-4B` via OpenAI-compatible vLLM/llama.cpp endpoint. |
| `MinutesDraftAdapter` | Drafts structured Vietnamese minutes JSON from corrected transcript + `ket_luan` rows. | Deterministic structured minutes builder preserving all `ket_luan` segment links and injecting a testable mismatch case when enabled for QA. | Local `Qwen3.5-4B` Vietnamese minutes prompt template. |

---

## 6. REST & WebSocket API Contract Specification

### 6.1 Standard Error Envelope
Every `/api/v1.0/hopro/*` error returns:
```json
{
  "error": {
    "code": "MACHINE_READABLE_CODE",
    "message": "Human-readable description",
    "details": {}
  }
}
```

### 6.2 Complete Endpoint Matrix

| Method & Path | Auth / Allowed Roles | Request Payload (Summary) | Response (`2xx`) | Key Error Codes |
|---|---|---|---|---|
| `POST /api/v1.0/hopro/auth/login/` | Public | `{employee_id, password}` | `200 {user, role, must_change_password, font_scale}` | `400`, `401 INVALID_CREDENTIALS`, `423 ACCOUNT_LOCKED` |
| `POST /api/v1.0/hopro/auth/change-password/` | Authenticated | `{current_password, new_password}` | `200 {must_change_password: false}` | `400 WEAK_PASSWORD` |
| `POST /api/v1.0/hopro/auth/logout/` | Authenticated | `{}` | `204 No Content` | `401` |
| `PATCH /api/v1.0/hopro/me/preferences/` | Authenticated | `{font_scale: "1.0"\|"1.2"\|"1.35"}` | `200 {font_scale}` | `400` |
| `POST /api/v1.0/hopro/me/consents/` | Authenticated | `{purpose, granted: bool, consent_version}` | `201 {id, granted_at}` | `400` |
| `POST /api/v1.0/hopro/enroll/sentences/{id}/` | Authenticated (with voice consent) | `multipart/form-data {audio}` | `200 {sentence_id, volume_ok, next_sentence, progress}` | `400 AUDIO_TOO_QUIET`, `403 CONSENT_REQUIRED` |
| `GET /api/v1.0/hopro/me/voice-profile/` | Authenticated | — | `200 {enrolled: bool, groups: [{group_id, merged_count, measured_count, p}]}` | `401` |
| `DELETE /api/v1.0/hopro/me/voice-profile/` | Authenticated | — | `200 {deleted: true, withdrawn_at}` | `401` |
| `GET /api/v1.0/hopro/meetings/` | `Participant`, `Secretary`, `Chair` | Query: `?status=&q=` | `200 {results: [...]}` | `403` |
| `POST /api/v1.0/hopro/meetings/` | `Secretary`, `Chair` | `{title, scheduled_at, mode, retention_days?, chair_id, secretary_id, participant_ids[]}` | `201 {id, room_slug, status}` | `400`, `403` |
| `GET/PATCH/DELETE /api/v1.0/hopro/meetings/{id}/` | Assigned `Secretary`, `Chair` (GET also `Participant`) | Partial fields / cancel | `200` / `204` | `403`, `404`, `409` |
| `POST /api/v1.0/hopro/meetings/{id}/documents/` | Assigned `Secretary`, `Chair` | `multipart/form-data {file}` (≤20MB) | `201 {id, extracted_terms[]}` | `400 INVALID_FILE_TYPE_OR_SIZE`, `403` |
| `POST /api/v1.0/hopro/meetings/{id}/terms/` | Assigned `Secretary`, `Chair` | `{terms: [{canonical_text, category, readings[]}]}` | `200 {count, terms[]}` | `400`, `403` |
| `POST /api/v1.0/hopro/meetings/{id}/consent/` | Invited user | `{granted: true, consent_version}` | `201 {has_consented: true}` | `403` |
| `POST /api/v1.0/hopro/meetings/{id}/join/` | Invited user (with consent) | `{device_type, is_remote_playback_device?}` | `200 {livekit_url, token, expanded_term_count}` | `403 RECORDING_CONSENT_REQUIRED`, `409 E2EE_INCOMPATIBLE` |
| `POST /api/v1.0/hopro/meetings/{id}/start/` | Assigned `Secretary` | `{}` | `200 {status: "live"}` | `403`, `409` |
| `POST /api/v1.0/hopro/meetings/{id}/pause/` | Assigned `Secretary` | `{}` | `200 {status: "paused"}` | `403` |
| `POST /api/v1.0/hopro/meetings/{id}/resume/` | Assigned `Secretary` | `{}` | `200 {status: "live"}` | `403` |
| `POST /api/v1.0/hopro/meetings/{id}/end/` | Assigned `Secretary` | `{}` | `202 {status: "processing", job_id}` | `403` |
| `WS /ws/hopro/meetings/{id}/live/` | Invited user (content access) | Server-push JSON events | `{type: "segment"\|"conclusion"\|"disconnect"\|"status", payload}` | Close `4403` |
| `POST /api/v1.0/hopro/segments/{id}/conclusion/` | Assigned `Secretary` | `{content, assignee_id?, due_date?}` | `201 {id, source_segment_ids}` | `400`, `403` |
| `POST /api/v1.0/hopro/meetings/{id}/normalize/` | Assigned `Secretary` / Internal | `{}` | `200 {normalized_count, ambiguous_count}` | `403` |
| `POST /api/v1.0/hopro/meetings/{id}/review-marked/` | Assigned `Secretary` / Internal | `{}` | `200 {selected, kept, llm_guesses, rejected_invalid}` | `403` |
| `GET /api/v1.0/hopro/me/pending-words/` | Authenticated (non-Admin or invited) | Query: `?meeting_id=` | `200 {items[<=10], expired_count}` | `401` |
| `POST /api/v1.0/hopro/marked-words/{id}/resolve/` | Original speaker or assigned `Secretary` | `{chosen_word, is_term_confirmation?, term_id?}` | `200 {status, profile_updated, pending_reading_id?}` | `403`, `410 PENDING_WORD_EXPIRED` |
| `POST /api/v1.0/hopro/meetings/{id}/minutes/` | Assigned `Secretary` / Internal | `{}` | `201 {id, version, status: "draft", has_watermark: true}` | `400 CONCLUSION_SOURCE_REQUIRED`, `403` |
| `GET/PATCH /api/v1.0/hopro/minutes/{id}/` | Assigned `Secretary`, `Chair` | `{version, content_json, llm_guess_decisions[]}` | `200 {id, version, status, mismatches[]}` | `403 ADMIN_CONTENT_ISOLATION`, `409 VERSION_CONFLICT` |
| `POST /api/v1.0/hopro/minutes/{id}/approve/` | Assigned `Secretary` | `{send_for_signing: true}` | `200 {status: "waiting_sign"}` | `403`, `409 UNAPPROVED_LLM_GUESS_REMAINING` |
| `POST /api/v1.0/hopro/minutes/{id}/sign/` | Assigned `Chair` | `{confirm: true}` | `200 {status: "signed", signed_at, content_sha256}` | `403`, `409` |
| `POST /api/v1.0/hopro/minutes/{id}/return/` | Assigned `Chair` | `{reason: "non-empty string"}` | `200 {status: "returned", return_reason}` | `400 REASON_REQUIRED`, `403` |
| `GET /api/v1.0/hopro/minutes/{id}/export/` | Assigned `Secretary`, `Chair` | Query: `?format=docx\|pdf` | `200 Binary attachment` | `403`, `409` |
| `GET /api/v1.0/hopro/audio/{id}/snippet/` | Authorized meeting member | Query: `?start_ms=&end_ms=` | `200 audio/ogg` (via media-auth) | `403`, `410 AUDIO_DELETED` |
| `GET/POST/PUT/DELETE /api/v1.0/hopro/terms/` | `Admin` (GET also `Secretary`/`Chair`) | `{category, canonical_text, vi_readings[], en_readings[], full_phrase, source}` | `200` / `201` | `403`, `409 DUPLICATE_TERM` |
| `POST /api/v1.0/hopro/terms/import-excel/` | `Admin` | `multipart/form-data {file.xlsx}` | `200 {imported, skipped, errors[]}` | `400`, `403` |
| `GET /api/v1.0/hopro/terms/pending/` | `Admin` | Query: `?status=pending` | `200 {results: [{id, term, heard_syllables, hit_count}]}` | `403` |
| `POST /api/v1.0/hopro/terms/pending/{id}/approve\|reject/` | `Admin` | `{}` | `200 {status}` | `403`, `404` |
| `GET/POST/PUT/DELETE /api/v1.0/hopro/units/` | `Admin` (GET also `Secretary`/`Chair`) | `{symbol, spoken_forms[]}` | `200` / `201` | `403` |
| `GET/POST/PATCH /api/v1.0/hopro/admin/accounts/` | `Admin` | `{employee_id, full_name, department, role, is_locked_by_admin?}` | `200` / `201 {id, temp_password?}` | `403`, `409` |
| `GET/POST/DELETE /api/v1.0/hopro/templates/` | `Admin` (GET also `Secretary`/`Chair`) | `multipart/form-data {file.docx}` | `201 {id, placeholders_valid, validation_report}` | `400 INVALID_TEMPLATE`, `403` |
| `GET/PUT /api/v1.0/hopro/settings/retention/` | `Admin` (GET also `Secretary`/`Chair`) | `{default_retention_days: 3\|7\|14, allow_secretary_override: bool}` | `200 {...}` | `400`, `403` |
| `GET /api/v1.0/hopro/admin/audio-deletion-logs/` | `Admin` | Query: `?from=&to=` | `200 {results: [{meeting_id, audio_id, executed_at, outcome}]}` | `403` |

---

## 7. Audio Retention & Deletion Lifecycle

1. **Creation:** When recording starts, `HoproMeeting.audio_delete_at` is set to `now + retention_days` (`3`, `7`, or `14` days from `RetentionPolicy`, or Secretary override when permitted). Every `MeetingAudio` object inherits `delete_at = meeting.audio_delete_at`.
2. **Encrypted Storage:** Audio chunks/files are uploaded to Garage S3 under `hopro/audio/{meeting_id}/{audio_id}.ogg` with server-side encryption enabled. Direct public access is disabled; playback uses authenticated backend snippet authorization.
3. **Hourly Deletion Beat Job (`hopro.tasks.purge_expired_audio`):**
   - Runs every 60 minutes via Celery Beat.
   - Queries `MeetingAudio.objects.filter(status='active', delete_at__lte=now())` **without filtering on `bien_ban.status`** (deletes even if unsigned).
   - Deletes the S3 object, updates `MeetingAudio.status='deleted'`, `deleted_at=now()`, sets `TranscriptSegment.audio_ref=None`, and appends an immutable `AudioDeletionAudit` row.
   - On S3 error, records `outcome='failed'` with opaque error code and leaves `status='active'` for automatic next-hour retry.
4. **Graceful UI Degradation:** Once deleted, `GET /api/v1.0/hopro/audio/{id}/snippet/` returns `410 Gone (AUDIO_DELETED)`, and the minutes viewer renders state `F21` (audio controls disabled with deletion notice; full text and `.docx`/`.pdf` export intact).
