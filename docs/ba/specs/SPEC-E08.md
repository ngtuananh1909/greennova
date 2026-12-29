# SPEC-E08 — Administration: Terminology, Self-Learning Queue, Templates, Audio Retention & Design System

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E08 |
| **Epic** | E08 — Administration: Terminology, Self-Learning Queue, Word Templates, Audio Retention & Design System |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | None (Design System `TASK-E08-002` has zero upstream code dependencies; Admin backend `TASK-E08-003` depends on `TASK-E01-003`) |
| **Linked Requirements** | BR-001, BR-005, BR-013, BR-014, BR-015, BR-019, BR-022, BR-024, FR-037, FR-038, FR-039, FR-040, FR-041, FR-042, NFR-004, NFR-005, NFR-007, NFR-008, NFR-009, NFR-010, NFR-011, NFR-012, NFR-013, NFR-016 |
| **Linked Tasks** | TASK-E08-001, TASK-E08-002, TASK-E08-003, TASK-E08-004, TASK-E08-005 |
| **Linked Acceptance Criteria** | AC-073, AC-074, AC-075, AC-076, AC-077, AC-078, AC-079, AC-080, AC-081, AC-082, AC-083, AC-084 |

---

## 1. Problem and Scope

### Problem Statement
HopRo requires an on-premises Admin governance suite (BSR terminology dictionary + Excel import, text-only self-learning reading approval queue `cach_doc_hoc_duoc`, measurement units, `.docx` minutes templates with placeholder validation, and 3/7/14-day encrypted audio retention with hourly deletion independent of signing) alongside the foundational HopRo Panda CSS design system (`hopro.css` tokens, local `Be Vietnam Pro` & `Tinos` fonts, Vietnamese `vi` primary locale, zero `#4e61f6` tokens) that every frontend epic builds upon.

### In Scope
1. Canonical HopRo Panda CSS design system (`src/frontend/panda.config.ts`), locally bundled `Be Vietnam Pro` & `Tinos` web fonts (zero CDN requests), Vietnamese (`vi`) primary `i18next` locale, global font-scale provider (`1.0× / 1.2× / 1.35×`), Design System Showcase (`PAGE-027`, `/dev/design-system`), and internal Flow Reference (`PAGE-022`, `/docs/flows`) (`FR-042`).
2. Admin Terminology Dictionary CRUD, duplicate detection (`409 DUPLICATE_TERM`), bulk `.xlsx` import, and soft-delete undo (`FR-037`, `PAGE-023`).
3. Admin Self-Learning Pending-Readings Queue (`cach_doc_hoc_duoc`) with text-only syllable display, `hit_count`, Approve (promotes to `thuat_ngu.learned_readings`), and Reject (hard-deletes row) (`FR-038`, `PAGE-029`).
4. Admin Measurement Units CRUD (`don_vi_do`) consumed by Detector D5 and `luật số` (`FR-039`, `PAGE-023`).
5. Admin Word `.docx` Minutes Template upload, required placeholder validation (`{{title}}`, `{{date}}`, `{{chair}}`, `{{secretary}}`, `{{participants}}`, `{{conclusions}}`, `{{signature}}`), and active default toggle (`FR-040`, `PAGE-025`).
6. Admin Audio Retention Policy (`3 / 7 / 14 days`, Secretary override toggle), hourly Celery Beat encrypted audio deletion job (`hopro.tasks.purge_expired_audio`) independent of minutes signing status, and immutable `AudioDeletionAudit` log (`FR-041`, `PAGE-026`).

### Out of Scope
1. Admin Account Management (covered in `SPEC-E01`).
2. Any Admin read access to meeting transcripts, audio, or minutes (explicitly forbidden by `BR-005`).

### Assumptions & Risks
- **A1**: `TASK-E08-002` (Design System + `vi` locale) is scheduled early so all Epic frontend tasks (`TASK-E01-004..TASK-E07-004`) build directly on canonical `hopro.css` Panda tokens.
- **Risk 1**: Accidental import of leftover `docs/Tài liệu/design/ds/itzone/tokens.json` (`#4e61f6`) or external Google Fonts CDN URLs breaking air-gapped operation. *Mitigation*: Automated CI/Gate C bundle grep check asserting zero `#4e61f6` occurrences and zero external font CDN links (`AC-083`).

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `frontend` (`src/frontend`) | Updates `panda.config.ts`, `src/frontend/src/styles/`, `src/frontend/src/assets/fonts/` (local `Be Vietnam Pro` & `Tinos`), `src/frontend/src/locales/vi/`; adds `src/frontend/src/features/hopro/admin/` (`AdminTermsPage`, `PendingReadingsTab`, `AdminTemplatesPage`, `AdminRetentionPage`, `DesignSystemShowcase`, `FlowReferencePage`). |
| `backend` (`src/backend`) | Adds `TerminologyEntry`, `PendingLearnedReading`, `MeasurementUnit`, `MinutesTemplate`, `RetentionPolicy`, `AudioDeletionAudit` in `src/backend/hopro/models.py`; `src/backend/hopro/views/admin_governance.py`; `src/backend/hopro/tasks/retention.py` (`purge_expired_audio`). |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `DESIGN.md`, `SPEC-E08.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Retention Deletion Independence (BR-022)**: `purge_expired_audio` queries `MeetingAudio.objects.filter(status='active', delete_at__lte=now())` WITHOUT checking `MeetingMinutes.status`. Expired audio is permanently deleted from Garage S3 even if minutes are `draft` or unsigned.
- **Idempotent Retry on Storage Error**: If S3 deletion raises an exception, `purge_expired_audio` writes an `AudioDeletionAudit(outcome='failed', error_code=...)` (content-free), leaves `MeetingAudio.status='active'`, and retries automatically on the next hourly beat tick (`AC-082`).
- **Text-Only Self-Learning (BR-019)**: `PendingLearnedReading` stores ONLY `heard_syllables` (string) and `hit_count`—zero audio references or audio bytes.
- **Zero-Regression Gate (NFR-011)**: Full `make test` across `backend`, `summary`, and `frontend` MUST pass with 0 regressions to `suitenumerique/meet` v1.42.0 (`AC-084`).

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `TerminologyEntry` (`hopro_thuat_ngu`): `id`, `category`, `canonical_text` (unique CI), `vi_readings` (JSONB), `en_readings` (JSONB), `full_phrase`, `learned_readings` (JSONB), `source`, `created_by`, `deleted_at` (soft-delete for undo).
- `PendingLearnedReading` (`hopro_cach_doc_hoc_duoc`): `id`, `term` (FK), `heard_syllables`, `hit_count`, `status` (`pending|approved|rejected`), `reviewed_by`, `reviewed_at`.
- `MeasurementUnit` (`hopro_don_vi_do`): `id`, `symbol`, `spoken_forms` (JSONB), `is_active`.
- `MinutesTemplate` (`hopro_mau_bien_ban`): `id`, `name`, `file_key`, `placeholders_valid`, `validation_report` (JSONB), `is_active`, `uploaded_by`.
- `RetentionPolicy` (`hopro_cau_hinh_luu_tru`): Singleton `default_retention_days` (`3|7|14`), `allow_secretary_override`, `updated_by`, `updated_at`.
- `AudioDeletionAudit` (`hopro_nhat_ky_xoa_am_thanh`): Immutable `id`, `meeting_id`, `audio_id`, `file_key`, `scheduled_delete_at`, `executed_at`, `outcome` (`deleted|failed`), `error_code`.

### 4.2 API Contracts & Error Envelopes
- `GET/POST/PUT/DELETE /api/v1.0/hopro/terms/` (+ `POST .../terms/{id}/restore/` for undo toast) | `403`, `409 DUPLICATE_TERM`.
- `POST /api/v1.0/hopro/terms/import-excel/`: `multipart/form-data {file.xlsx}` → `200 {imported, skipped, errors[]}`.
- `GET /api/v1.0/hopro/terms/pending/` & `POST /api/v1.0/hopro/terms/pending/{id}/approve|reject/`.
- `GET/POST/PUT/DELETE /api/v1.0/hopro/units/`.
- `GET/POST/DELETE /api/v1.0/hopro/templates/` (+ `POST .../templates/{id}/activate/`) | `400 INVALID_TEMPLATE`.
- `GET/PUT /api/v1.0/hopro/settings/retention/` & `GET /api/v1.0/hopro/admin/audio-deletion-logs/`.

### 4.3 UI States & Accessibility
- Pages: `PAGE-022` (`Z1–Z3`), `PAGE-023` (`G1–G7`), `PAGE-025` (`G13–G14`), `PAGE-026` (`G15–G17`), `PAGE-027` (`H1–H10`), `PAGE-029` (Pending Learned Readings tab).
- Design tokens: `--pri: #1f7a3f`, `--focus: #7fa8f5` (3px ring), 48px primary controls, dual-channel `.wd` tokens, `1.0× / 1.2× / 1.35×` root scale.

### 4.4 AI / RAG Pipeline
- N/A directly; Admin terminology, learned readings, and units feed `SPEC-E03`, `SPEC-E05`, and `SPEC-E06`.

---

## 5. Security, Privacy & KB Impact Controls

- All Admin write endpoints enforce `IsHoproAdmin`; non-Admin mutations return `403 Forbidden`.
- `AudioDeletionAudit` is append-only (no `PUT`/`DELETE` endpoint) and contains zero speech or transcript data (`NFR-008`, `NFR-016`).

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive Admin governance and HopRo design system spec in docs/ba.
Evidence required: Unit/integration tests for AC-073..AC-084 and full make test pass.
```

---

## 6. Testing Strategy & Quality Gates

- Backend tests (`src/backend/hopro/tests/test_admin_governance.py`): terms CRUD + duplicate `409` + Excel import + undo, pending approve/reject, units CRUD + `luật số` integration, `.docx` template valid/corrupt validation, hourly `purge_expired_audio` (deletes unsigned meeting audio + S3 failure retry audit).
- Frontend tests & build check: `npm run lint && npm run build && npm test`, plus automated check verifying `#1f7a3f` present, local fonts bundled, zero `#4e61f6`, zero external CDN URLs.
- Full monorepo regression: `make test` (`AC-084`).

---

## 7. Migration & Rollback Strategy

- Forward: Additive migration creating 6 Admin/retention tables and Celery Beat schedule for `purge_expired_audio`.
- Rollback: Reverse migration drops only those 6 tables; `suitenumerique/meet` core untouched.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E08
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: e05ecbeb9521ffe683a297212093182d528c08061c396ce1613f6db81d4ecb1c
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
