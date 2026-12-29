# SPEC-E07 — Meeting Minutes Drafting, Cross-Check, Approval, Signing & Export

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E07 |
| **Epic** | E07 — Meeting Minutes Drafting, Cross-Check, Approval, Signing & Export |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | SPEC-E06 |
| **Linked Requirements** | BR-005, BR-016, BR-020, BR-021, BR-022, BR-023, FR-032, FR-033, FR-034, FR-035, FR-036, NFR-002, NFR-008, NFR-009, NFR-010, NFR-012, NFR-013, NFR-015, NFR-016 |
| **Linked Tasks** | TASK-E07-001, TASK-E07-002, TASK-E07-003, TASK-E07-004, TASK-E07-005 |
| **Linked Acceptance Criteria** | AC-063, AC-064, AC-065, AC-066, AC-067, AC-068, AC-069, AC-070, AC-071, AC-072 |

---

## 1. Problem and Scope

### Problem Statement
HopRo must draft structured Vietnamese meeting minutes linked directly to source transcript segments, automatically cross-check numbers/dates/names/terms against the normalized transcript (highlighting discrepancies in red `.wd.lech`), enforce Secretary review of all `LLM đoán` items before sending for signature, protect concurrent edits with optimistic locking, enable responsive Mobile + Desktop signing or return-with-reason by the Chair, and export approved/signed minutes to `.docx` and `.pdf` even after raw audio has expired and been deleted.

### In Scope
1. Pluggable `MinutesDraftAdapter` (`mock` + `live` `Qwen3.5-4B` contract) enforcing `ket_luan.source_segment_ids >= 1` (`400 CONCLUSION_SOURCE_REQUIRED`) and stamping Luật 134/2025 watermark `"bản gỡ tự động, chưa kiểm tra"` on all unapproved versions (`FR-032`).
2. Automated cross-checker comparing numbers, dates, proper names, and BSR terms in draft `bien_ban` against the normalized transcript and flagging discrepancies with `.wd.lech` (`Khác với lời nói`) (`FR-033`).
3. Secretary Minutes Review Desk (`PAGE-020`) with integrated `LLM đoán` & `luật số` Provenance Review Panel (`PAGE-028`), optimistic `version` locking (`409 VERSION_CONFLICT`), mandatory `LLM đoán` approval gate (`409 UNAPPROVED_LLM_GUESS_REMAINING`), inline `.doc` serif editor, and Send-for-Signing flow (`FR-034`).
4. Responsive Chair Signing Queue & Decision on Mobile (`PAGE-021`) and Desktop (`PAGE-030`) with 3-conclusion summary, source audio playback, Sign (`POST .../sign/` recording Chair ID, timestamp, `content_sha256`, and removing watermark), and Return with mandatory reason (`POST .../return/`) (`FR-035`).
5. `.docx` and `.pdf` export (`GET /api/v1.0/hopro/minutes/{id}/export?format=docx|pdf`) using the active Admin `.docx` template, plus graceful post-audio-deletion UI (`F21`, `410 AUDIO_DELETED`) (`FR-036`).

### Out of Scope
1. Admin `.docx` template management and hourly audio deletion scheduler (`SPEC-E08`).

### Assumptions & Risks
- **A1**: PDF export converts the rendered `.docx` locally on-premises via LibreOffice headless (`soffice --headless --convert-to pdf`) or WeasyPrint with zero external network calls (`NFR-005`).
- **Risk 1**: Unapproved `LLM đoán` words leaking into official signed minutes. *Mitigation*: Server-side gate in `POST .../approve/` queries all `MarkedWord(status='llm_guess')` for the meeting and rejects with `409 UNAPPROVED_LLM_GUESS_REMAINING` if count > 0.

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `summary` (`src/summary`) | Adds `src/summary/summary/hopro/minutes_draft.py` (`MinutesDraftAdapter` mock/live + `cross_check_minutes()`) exposed via `/api/v2/hopro/minutes-draft`. |
| `backend` (`src/backend`) | Adds `MeetingMinutes` (`bien_ban`) in `src/backend/hopro/models.py`; `src/backend/hopro/views/minutes.py` (`create`, `detail/patch`, `approve`, `sign`, `return`, `export`); `src/backend/hopro/services/exporter.py` (`.docx`/`.pdf` rendering). |
| `frontend` (`src/frontend`) | Adds `src/frontend/src/features/hopro/minutes/` (`MinutesListPage`, `MinutesReviewDesk` `PAGE-020`, `LLMProvenancePanel` `PAGE-028`, `ChairSigningMobile` `PAGE-021`, `ChairSigningDesktop` `PAGE-030`). |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `SPEC-E07.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Conclusion Traceability (BR-020)**: Every conclusion in `bien_ban` MUST reference `≥ 1` valid `TranscriptSegment.id`; empty `source_segment_ids` fails with `400 CONCLUSION_SOURCE_REQUIRED`.
- **Watermark Invariant (BR-021)**: `has_watermark=True` (`"bản gỡ tự động, chưa kiểm tra"`) on all `draft`, `reviewed`, `waiting_sign`, and `returned` minutes until Secretary approval / Chair signing transitions per policy; permanently removed on `signed`.
- **Optimistic Concurrency (NFR-013)**: `PATCH /api/v1.0/hopro/minutes/{id}/` requires `version == current_db_version`, incrementing atomically (`F('version') + 1`) or returning `409 VERSION_CONFLICT`.
- **Strict Role Separation (BR-005)**: Only assigned `Secretary` may edit/approve/send; only assigned `Chair` may sign/return; `Admin` receives `403 ADMIN_CONTENT_ISOLATION`.

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `MeetingMinutes` (`hopro_bien_ban`): `id`, `meeting`, `version` (PositiveInt, optimistic lock), `status` (`draft|reviewed|waiting_sign|returned|signed`), `content_json` (JSONB sections, conclusions, `mismatches[]`), `has_watermark` (bool), `approved_by`, `approved_at`, `signed_by`, `signed_at`, `content_sha256`, `return_reason`, `template` (FK `MinutesTemplate`), `docx_key`, `pdf_key`.

### 4.2 API Contracts & Error Envelopes
- `POST /api/v1.0/hopro/meetings/{id}/minutes/`: `201 {id, version: 1, status: "draft", has_watermark: true, mismatches[]}` | `400 CONCLUSION_SOURCE_REQUIRED`.
- `GET/PATCH /api/v1.0/hopro/minutes/{id}/`: `{version, content_json, llm_guess_decisions[]}` → `200 {id, version, status, mismatches[]}` | `403 ADMIN_CONTENT_ISOLATION`, `409 VERSION_CONFLICT`.
- `POST /api/v1.0/hopro/minutes/{id}/approve/`: `{send_for_signing: true}` → `200 {status: "waiting_sign"}` | `409 UNAPPROVED_LLM_GUESS_REMAINING`.
- `POST /api/v1.0/hopro/minutes/{id}/sign/`: `{confirm: true}` → `200 {status: "signed", signed_at, content_sha256}`.
- `POST /api/v1.0/hopro/minutes/{id}/return/`: `{reason}` → `200 {status: "returned", return_reason}` | `400 REASON_REQUIRED`.
- `GET /api/v1.0/hopro/minutes/{id}/export/?format=docx|pdf`: `200` binary attachment (`application/vnd.openxmlformats-officedocument.wordprocessingml.document` or `application/pdf`).

### 4.3 UI States & Accessibility
- Pages: `PAGE-020` (`F9–F21`), `PAGE-021` (`F22–F30`), `PAGE-028` (`LLM đoán`/`luật số` drawer & filter pill), `PAGE-030` (Chair desktop split-pane + Create Meeting CTA).
- Official minutes document renders in `.doc` serif typography (`'Times New Roman', Tinos, serif`).
- Post-audio-deletion state (`F21`): disabled audio buttons + informative notice while text and `.docx`/`.pdf` export remain active.

### 4.4 Pluggable AI Adapter (`MinutesDraftAdapter`)
- `HOPRO_AI_MODE=mock`: Builds deterministic structured Vietnamese minutes preserving all `ket_luan` segment links, with an optional QA flag to inject a testable number mismatch (`92%` vs `95%`) for cross-check verification.
- `HOPRO_AI_MODE=live`: Invokes local `Qwen3.5-4B` with Vietnamese BSR minutes template prompt, followed by deterministic `cross_check_minutes()`.

---

## 5. Security, Privacy & KB Impact Controls

- Signing computes deterministic SHA-256 over canonical `content_json` (`content_sha256`) and logs a content-free audit event (`NFR-016`).
- Exported files are generated on-demand or cached encrypted in S3 and served only to assigned `Secretary`/`Chair`.

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive minutes drafting, review, signing, and export spec in docs/ba.
Evidence required: Unit/integration tests for AC-063..AC-072.
```

---

## 6. Testing Strategy & Quality Gates

- Summary tests (`src/summary/tests/test_minutes_crosscheck.py`): conclusion source validation, `92%` vs `95%` `.wd.lech` detection, zero-mismatch clean case.
- Backend tests (`src/backend/hopro/tests/test_minutes_workflow.py`): `409 UNAPPROVED_LLM_GUESS_REMAINING`, `409 VERSION_CONFLICT`, Chair sign (`content_sha256` + watermark removal), Chair return empty/valid reason, `.docx`/`.pdf` export, `410 AUDIO_DELETED` graceful response, Admin `403`.
- Frontend tests (`src/frontend/src/features/hopro/minutes/__tests__/`): `PAGE-020`, `PAGE-021`, `PAGE-028`, `PAGE-030` states including `F21`.

---

## 7. Migration & Rollback Strategy

- Forward: Additive migration creating `hopro_bien_ban`.
- Rollback: Reverse migration drops `hopro_bien_ban` without affecting existing `core_recording` or `summary` v2.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E07
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: 95d30c9ac632a011547ed1846ba715beb69fc3a1677bdbf3028aeafa00227c79
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
