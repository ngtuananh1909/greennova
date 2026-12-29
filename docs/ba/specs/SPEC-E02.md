# SPEC-E02 — Voice Consent, 13-Group Enrollment & Personal Voice Profile

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E02 |
| **Epic** | E02 — Voice Consent, 13-Group Enrollment & Personal Voice Profile |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | SPEC-E01 |
| **Linked Requirements** | BR-006, BR-008, BR-009, BR-010, BR-023, FR-006, FR-007, FR-008, FR-009, FR-010, NFR-003, NFR-008, NFR-009, NFR-010, NFR-012, NFR-015, NFR-016 |
| **Linked Tasks** | TASK-E02-001, TASK-E02-002, TASK-E02-003, TASK-E02-004, TASK-E02-005 |
| **Linked Acceptance Criteria** | AC-011, AC-012, AC-013, AC-014, AC-015, AC-016, AC-017, AC-018, AC-019, AC-020 |

---

## 1. Problem and Scope

### Problem Statement
To accurately correct Quảng Ngãi phonetic mergers without degrading non-local speakers, HopRo must collect legally compliant voice consent (Luật 91/2025 Điều 9, 10, 14 & NĐ 356/2025), guide users through an adaptive 13-to-39-sentence enrollment session across all 13 documented phonetic merger groups, compute Bayesian merger probabilities, and allow instant permanent deletion of the personal voice profile.

### In Scope
1. Participant Home (`/home`, `PAGE-004`) showing upcoming meetings, pending words badge, and voice enrollment status.
2. Voice Consent screen (`PAGE-005`) with 2 separate, strictly un-prechecked checkboxes (`voice_profile` required, `model_improvement` optional) persisted to `ConsentRecord` (`dong_y`).
3. Browser microphone permission check, blocked recovery UI (`B10`), and RMS audio level validation (`"Tiếng quá nhỏ"`).
4. Adaptive 2-round enrollment API (`POST /api/v1.0/hopro/enroll/sentences/{id}/`) using pluggable `EnrollmentScorerAdapter` (`HOPRO_AI_MODE=mock|live`), computing `p = (merged_count + 0.5) / (measured_count + 1)` across 13 groups (13 Round 1 sentences + 2 Round 2 sentences per merged group, max 39 sentences).
5. Personal Voice Profile screen (`PAGE-007`) with expandable 13-group probabilities, re-enrollment, and immediate permanent deletion (`DELETE /api/v1.0/hopro/me/voice-profile/`).

### Out of Scope
1. Real-time meeting phonetic correction (`SPEC-E05`).
2. Per-meeting recording consent (`SPEC-E04`).

### Assumptions & Risks
- **A1**: Enrollment prompt sentences (13 Round 1 + 26 Round 2) are stored as static versioned fixtures in `src/backend/hopro/fixtures/enrollment_sentences.json`; target words are NEVER exposed in the frontend API response.
- **Risk 1**: Acoustic forced-alignment model is not yet deployed during MVP. *Mitigation*: `EnrollmentScorerAdapter` runs deterministic mock scoring in `HOPRO_AI_MODE=mock` so Round 1 → Round 2 branching, RMS checks, and Bayesian math are 100% tested end-to-end.

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `backend` (`src/backend`) | Adds `ConsentRecord`, `VoiceProfileGroup` in `src/backend/hopro/models.py`; `src/backend/hopro/ai_adapters/enrollment.py` (`EnrollmentScorerAdapter` ABC + mock/live implementations); `src/backend/hopro/views/voice.py` and `services/enrollment.py`. |
| `frontend` (`src/frontend`) | Adds `src/frontend/src/features/hopro/voice/` (`ParticipantHomePage`, `VoiceConsentPage`, `VoiceEnrollPage`, `VoiceProfilePage`, `useMicLevelMeter`). |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `SPEC-E02.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Consent-Before-Enrollment Gate**: `POST /api/v1.0/hopro/enroll/sentences/{id}/` verifies an active (`withdrawn_at IS NULL`) `ConsentRecord(purpose='voice_profile')` for `request.user`, returning `403 CONSENT_REQUIRED` otherwise.
- **Self-Only Isolation**: All voice profile endpoints operate exclusively on `request.user` (`/me/voice-profile/`); no cross-user ID parameter exists.
- **Hard Deletion on Withdrawal**: `DELETE /api/v1.0/hopro/me/voice-profile/` executes inside a single DB transaction: hard-deletes all `VoiceProfileGroup` rows for `request.user`, stamps `withdrawn_at = now()` on active `voice_profile` consent rows, and emits a content-free audit event.
- **Hidden Target Words**: API responses for enrollment sentences return only `{sentence_id, text, round, index, total}`—never `target_words` or `group_ids`.

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `ConsentRecord` (`hopro_dong_y`): `id`, `user` (FK `core.User`), `meeting` (nullable FK), `purpose` (`voice_profile|model_improvement|meeting_recording`), `consent_version`, `consent_text_hash`, `granted_at`, `withdrawn_at` (nullable), `client_meta` (JSONB, content-free).
- `VoiceProfileGroup` (`hopro_ho_so_giong`): `user` (FK), `group_id` (SmallInt 1..13, unique with `user`), `merged_count` (Int), `measured_count` (Int), `probability` (Float, `(merged_count + 0.5) / (measured_count + 1)`), `updated_at`.

### 4.2 API Contracts & Error Envelopes
- `POST /api/v1.0/hopro/me/consents/`: `{purpose, granted: bool, consent_version}` → `201 {id, purpose, granted_at}`.
- `POST /api/v1.0/hopro/enroll/sentences/{id}/`: `multipart/form-data {audio}` → `200 {sentence_id, volume_ok: true, next_sentence: {...}|null, progress: {completed, total, round}}` | `400 AUDIO_TOO_QUIET`, `403 CONSENT_REQUIRED`.
- `GET /api/v1.0/hopro/me/voice-profile/`: `200 {enrolled: bool, groups: [{group_id, name, merged_count, measured_count, probability}]}`.
- `DELETE /api/v1.0/hopro/me/voice-profile/`: `200 {deleted: true, withdrawn_at}`.

### 4.3 UI States & Accessibility
- Pages: `PAGE-004` (`B1–B2`, `B17`), `PAGE-005` (`B7–B10`), `PAGE-006` (`B11–B16`, `B18`), `PAGE-007` (`B19–B22`).
- Enrollment sentence card renders at 30px readable size with live audio level bar (`.lv`), record/stop/playback/re-record controls, exit-midway confirm modal (`B18`), and `"Tiếng quá nhỏ"` retry alert (`B14`).

### 4.4 Pluggable AI Adapter (`EnrollmentScorerAdapter`)
- Protocol in `src/backend/hopro/ai_adapters/enrollment.py`:
  - `score_sentence(sentence_id: int, audio_bytes: bytes, mime_type: str) -> EnrollmentScoreResult(rms_db, volume_ok, group_observations: list[GroupObservation(group_id, measured, merged)])`.
- `mock` mode computes real RMS energy from WAV/PCM bytes (or test header override) and returns deterministic group observations exercising both Round 1 completion and Round 2 expansion up to 39 sentences.
- `live` mode calls `hoang`'s forced-alignment / Gipformer 1.5 service via configured URL.

---

## 5. Security, Privacy & KB Impact Controls

- Enrollment audio clips are processed transiently in memory for scoring and immediately discarded unless `model_improvement` consent is explicitly active (and even then stripped of user identity).
- Zero speech text or audio bytes written to application logs (`NFR-008`).

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive voice-profile domain in docs/ba.
Evidence required: Unit/integration tests for AC-011..AC-020.
```

---

## 6. Testing Strategy & Quality Gates

- Backend tests (`src/backend/hopro/tests/test_voice_enrollment.py`): consent gating, RMS rejection, Bayesian formula accuracy, 13→39 adaptive cap, hard deletion + withdrawal timestamp, cross-user isolation.
- Frontend tests (`src/frontend/src/features/hopro/voice/__tests__/`): un-prechecked default checkboxes, mic blocked recovery UI, low-volume retry, delete confirmation.

---

## 7. Migration & Rollback Strategy

- Forward: Additive migration creating `hopro_dong_y` and `hopro_ho_so_giong`.
- Rollback: Reverse migration drops only the two new tables.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E02
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: 1c14f55c0dfc85b6f75316dc0fcb9c4626ac91e0edabfb076b6bab5c9dd37b2a
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
