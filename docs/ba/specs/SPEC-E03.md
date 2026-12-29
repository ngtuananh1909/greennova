# SPEC-E03 — Meeting Lifecycle, Document Ingestion & Per-Meeting Terminology

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E03 |
| **Epic** | E03 — Meeting Lifecycle, Document Ingestion & Per-Meeting Terminology |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | SPEC-E01, SPEC-E02 |
| **Linked Requirements** | BR-001, BR-005, BR-013, BR-022, BR-023, FR-011, FR-012, FR-013, FR-014, FR-015, NFR-003, NFR-008, NFR-010, NFR-012, NFR-015 |
| **Linked Tasks** | TASK-E03-001, TASK-E03-002, TASK-E03-003, TASK-E03-004, TASK-E03-005 |
| **Linked Acceptance Criteria** | AC-021, AC-022, AC-023, AC-024, AC-025, AC-026, AC-027, AC-028, AC-029, AC-030 |

---

## 1. Problem and Scope

### Problem Statement
`Secretary` and `Chair` users need a responsive 3-step workflow to schedule BSR meetings (`in_room`, `online`, `hybrid`), upload meeting documents (`.docx`, `.xlsx`, `.pdf` ≤ 20 MB) to auto-extract domain terminology, review/edit per-meeting terms, and dynamically expand reading variants in-memory per participant at join time using each participant's voice profile (`p ≥ 0.6`).

### In Scope
1. `HoproMeeting` (`cuoc_hop`, 1:1 linked to `core.Room`), `MeetingParticipant` (`nguoi_tham_du`), `MeetingDocument` (`tai_lieu`), and `MeetingTermOverride` (`thu_muc_thu_tu_hop`).
2. Meeting list, status filtering, search, detail, and cancellation with confirmation (`FR-011`).
3. Responsive 3-step Create Meeting Wizard for `Secretary` and `Chair` (`FR-012`, `PAGE-015`, `PAGE-016`, plus Chair entry from `PAGE-030`).
4. Document upload & automated term/acronym extraction (`.docx`, `.xlsx`, `.pdf`, max 20 MB) merged with global BSR `thuat_ngu` (`FR-013`, `FR-014`).
5. Join-time personalized reading expansion (`p ≥ 0.6` in-memory per track, never persisted to `thuat_ngu`) and meeting-document trigram LM blending (`FR-015`).

### Out of Scope
1. Live recording, LiveKit room media UI, and audio deduplication (`SPEC-E04`).
2. Global Admin terminology CRUD (`SPEC-E08`).

### Assumptions & Risks
- **A1**: Creating a `HoproMeeting` automatically provisions a linked `core.Room` via existing `suitenumerique/meet` room creation logic so LiveKit room slugs and webhooks remain 100% compatible.
- **Risk 1**: Large or malformed PDFs/DOCX files could block HTTP workers. *Mitigation*: Enforce strict 20 MB limit and MIME/magic-byte validation synchronously; parse text using safe bounded libraries (`python-docx`, `openpyxl`, `pypdf`) with timeout/size caps.

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `backend` (`src/backend`) | Adds `HoproMeeting`, `MeetingParticipant`, `MeetingDocument`, `MeetingTermOverride` in `src/backend/hopro/models.py`; `src/backend/hopro/views/meetings.py`; `src/backend/hopro/services/doc_extractor.py`; `src/backend/hopro/services/term_expander.py` (join-time expansion + LM blending). |
| `frontend` (`src/frontend`) | Adds `src/frontend/src/features/hopro/meetings/` (`MeetingsDashboardPage`, `MeetingDetailPage`, `MeetingPreviewPage`, `CreateMeetingWizard` Steps 1–3). |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `SPEC-E03.md`. |

---

## 3. Architecture and Invariant Boundaries

- **1:1 `core.Room` Binding**: Every `HoproMeeting` references a `core.Room` without altering `core.Room` columns or existing `/api/v1.0/rooms/` endpoints.
- **In-Memory Expansion Only (BR-013)**: Personalized reading variants generated from a speaker's `ho_so_giong` groups with `p ≥ 0.6` are computed at join time and passed to that participant's ASR track config only—NEVER written to `thuat_ngu` or shared with other speakers.
- **RBAC**: Only `Secretary` and `Chair` may create meetings or manage meeting documents/terms. `Admin` is denied access to meeting content (`403 ADMIN_CONTENT_ISOLATION`).

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `HoproMeeting` (`hopro_cuoc_hop`): `id`, `room` (1:1 `core.Room`), `title`, `mode` (`in_room|online|hybrid`), `scheduled_at`, `chair` (FK `User`), `secretary` (FK `User`), `status` (`scheduled|live|paused|processing|draft|waiting_sign|returned|signed|cancelled`), `retention_days`, `audio_delete_at`, `created_at`.
- `MeetingParticipant` (`hopro_nguoi_tham_du`): `meeting`, `user` (unique pair), `meeting_role` (`participant|secretary|chair`), `has_consented`, `consented_at`, `is_remote_playback_device`.
- `MeetingDocument` (`hopro_tai_lieu`): `id`, `meeting`, `file_key` (S3), `original_name`, `mime_type`, `size_bytes` (≤ 20 MB), `extracted_terms` (JSONB), `uploaded_by`, `created_at`.
- `MeetingTermOverride` (`hopro_thu_muc_thu_tu_hop`): `meeting`, `canonical_text`, `category`, `readings` (JSONB), `source` (`global|extracted|manual`).

### 4.2 API Contracts & Error Envelopes
- `GET /api/v1.0/hopro/meetings/?status=&q=`: Filtered list of meetings where `request.user` is invited/assigned.
- `POST /api/v1.0/hopro/meetings/`: `{title, scheduled_at, mode, retention_days?, chair_id, secretary_id, participant_ids[]}` → `201 {id, room_slug, status}`.
- `GET/PATCH/DELETE /api/v1.0/hopro/meetings/{id}/`: Detail, update, or cancel (`status='cancelled'`).
- `POST /api/v1.0/hopro/meetings/{id}/documents/`: `multipart/form-data {file}` (≤ 20 MB, `.docx`/`.xlsx`/`.pdf`) → `201 {id, extracted_terms[]}` | `400 INVALID_FILE_TYPE_OR_SIZE`.
- `POST /api/v1.0/hopro/meetings/{id}/terms/`: `{terms: [{canonical_text, category, readings[]}]}` → `200 {count, terms[]}` | `403`.

### 4.3 UI States & Accessibility
- Pages: `PAGE-008` (`C1`), `PAGE-013` (`E1–E6`), `PAGE-014` (`E7`), `PAGE-015` (`E8–E13`, `E20`), `PAGE-016` (`E14–E19`).
- Responsive desktop + mobile layout; inline Step 1 validation (`E11`), unsaved-exit confirmation (`E20`), upload progress (`E15`), file error state (`E17`), manual term dialog (`E18`), invite confirmation (`E19`).

### 4.4 Personalized Term Expansion & LM Blending Service
- `TermExpanderService.expand_for_speaker(meeting_id, user_id) -> list[ExpandedTerm]`:
  - Loads meeting terms (`thuat_ngu` + `MeetingTermOverride`) and speaker's `VoiceProfileGroup` where `probability >= 0.6`.
  - Applies deterministic 13-group phonetic substitution rules (e.g., Group 13 `ep → êp`: `"e-rờ ép xê xê"` → `"e-rờ ếp xê xê"`) strictly in memory.
  - Returns base readings cleanly if speaker has no voice profile or all groups `p < 0.6`.
- `MeetingLMBlenderAdapter` (`HOPRO_AI_MODE=mock|live`): extracts trigram counts from `MeetingDocument` text into a lightweight per-meeting LM cache for `PhoneticScorerAdapter`.

---

## 5. Security, Privacy & KB Impact Controls

- Meeting documents stored in private Garage S3 bucket with content-free metadata logging.
- Strict MIME + extension + size (20 MB) validation prevents arbitrary executable uploads.

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive meeting lifecycle domain in docs/ba.
Evidence required: Unit/integration tests for AC-021..AC-030.
```

---

## 6. Testing Strategy & Quality Gates

- Backend tests (`src/backend/hopro/tests/test_meetings_terms.py`): CRUD, RBAC, cancellation, 20 MB/invalid file rejection, term extraction, join-time `p >= 0.6` in-memory expansion (verifying `thuat_ngu` row count unchanged).
- Frontend tests (`src/frontend/src/features/hopro/meetings/__tests__/`): 3-step wizard validation, file error state, mobile/desktop responsive checks.

---

## 7. Migration & Rollback Strategy

- Forward: Additive migration creating `hopro_cuoc_hop`, `hopro_nguoi_tham_du`, `hopro_tai_lieu`, `hopro_thu_muc_thu_tu_hop`.
- Rollback: Reverse migration drops these 4 tables without impacting `core_room`.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E03
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: d5e5637ae2df8eaecb37baf36c94e128378fb563d106731dd67fe00a7cec401d
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
