# SPEC-E06 — Post-Meeting Pipeline: Normalization, Constrained LLM Review & Participant Word Confirmation

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E06 |
| **Epic** | E06 — Post-Meeting Pipeline: Deterministic Normalization, Constrained LLM Review & Participant Word Confirmation |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | SPEC-E05 |
| **Linked Requirements** | BR-009, BR-015, BR-016, BR-017, BR-018, BR-019, BR-023, FR-027, FR-028, FR-029, FR-030, FR-031, NFR-002, NFR-008, NFR-010, NFR-012, NFR-015 |
| **Linked Tasks** | TASK-E06-001, TASK-E06-002, TASK-E06-003, TASK-E06-004, TASK-E06-005 |
| **Linked Acceptance Criteria** | AC-053, AC-054, AC-055, AC-056, AC-057, AC-058, AC-059, AC-060, AC-061, AC-062 |

---

## 1. Problem and Scope

### Problem Statement
Once the Secretary ends a live recording, HopRo must run a deterministic post-meeting pipeline without deadlocking: (1) normalize unambiguous spoken numbers/dates/units (`luật số`) while preserving ambiguous shorthand as `còn nghi`, (2) invoke a pluggable constrained LLM review adapter (`HOPRO_AI_MODE=mock|live`) strictly limited to marked spans with candidate validation and `LLM đoán` gating, (3) assign at most 10 remaining uncertain sentences per speaker with a 24-hour TTL and automatic Secretary escalation, and (4) propagate human confirmations atomically to the transcript, draft minutes, speaker voice profile, and text-only self-learning queue (`cach_doc_hoc_duoc`) while strictly prohibiting LLM self-training.

### In Scope
1. Deterministic `luật số` normalizer in `src/summary/summary/hopro/normalizer.py` + `POST /api/v1.0/hopro/meetings/{id}/normalize/` (`FR-027`).
2. Pluggable `ConstrainedLLMReviewAdapter` (`mock` + `live` `Qwen3.5-4B` contract) + strict JSON validator rejecting out-of-list `select` values and tagging `guess` outputs as `status='llm_guess'` (`LLM đoán`) (`FR-028`).
3. Post-meeting Celery chain orchestration with graceful fallback to deterministic normalized transcript on LLM timeout/malformed JSON (`FR-031`, `PAGE-018`).
4. Participant Pending-Word queue (`GET /api/v1.0/hopro/me/pending-words/`) capped at 10 items/speaker/meeting with 24h TTL + Celery escalation task (`FR-029`, `PAGE-019`).
5. Atomic word resolution (`POST /api/v1.0/hopro/marked-words/{id}/resolve/`) propagating to `tu_danh_dau`, `doan.final_text`, draft `bien_ban`, speaker's `ho_so_giong` (speaker-confirmed phonetic mergers only), and `cach_doc_hoc_duoc` (text-only, zero audio) (`FR-030`).

### Out of Scope
1. Draft minutes generation, cross-check, Secretary `LLM đoán` approval desk, and Chair signing (`SPEC-E07`).
2. Admin approval/rejection of `cach_doc_hoc_duoc` (`SPEC-E08`).

### Assumptions & Risks
- **A1**: Existing `src/summary` v2 FastAPI endpoints remain 100% preserved; HopRo adds `/api/v2/hopro/normalize` and `/api/v2/hopro/review-marked`.
- **Risk 1**: LLM hallucinating a word outside the candidate list or contaminating voice profiles. *Mitigation*: Deterministic post-validator rejects any `select` not in `candidates` (falls back to `original_word`), tags `guess` as `llm_guess`, and backend code enforces that LLM paths have zero write access to `ho_so_giong` or `cach_doc_hoc_duoc` (`BR-017`).

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `summary` (`src/summary`) | Preserves existing `summary/api/` v2 routes. Adds `src/summary/summary/hopro/` (`normalizer.py`, `llm_review.py`, `schemas.py`, `router.py`) mounted under `/api/v2/hopro/`. |
| `backend` (`src/backend`) | Adds `src/backend/hopro/tasks/post_meeting.py` (Celery chain + 24h escalation beat job) and `src/backend/hopro/views/post_meeting.py` (`normalize`, `review-marked`, `me/pending-words`, `marked-words/{id}/resolve`). |
| `frontend` (`src/frontend`) | Adds `src/frontend/src/features/hopro/post_meeting/` (`ProcessingPage` `PAGE-018`, `PendingWordsPage` `PAGE-019` with `.aud` snippet player and 24h expiry state). |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `SPEC-E06.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Deterministic `luật số` (BR-015)**: Pure rule engine (never LLM) handles unambiguous integers, decimals (*"phẩy"* → `,`), percentages (*"phần trăm"* → `%`), dates, and Admin-managed `don_vi_do` units (`changed_by='rule'`). Ambiguous shorthand (e.g., *"hai tỷ tám"*) MUST remain text with `status='uncertain'`.
- **Anti-Self-Training Invariant (BR-017)**: `ConstrainedLLMReviewAdapter` outputs NEVER modify `VoiceProfileGroup` (`ho_so_giong`) or `PendingLearnedReading` (`cach_doc_hoc_duoc`). Only `resolve()` invoked by the original speaker or assigned Secretary may update them.
- **Pending-Word Cap & 24h TTL (BR-018)**: At most 10 highest-priority uncertain sentences are assigned to each speaker (`assigned_to_speaker=True`, `expires_at = now + 24h`). Excess items route directly to Secretary review. After `expires_at`, `resolve()` by speaker returns `410 PENDING_WORD_EXPIRED` and a Celery beat task escalates unresolved items to Secretary.

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- Uses `TranscriptSegment`, `SpecialSpan`, `MarkedWord`, `VoiceProfileGroup`, and `PendingLearnedReading` (`cach_doc_hoc_duoc`: `term`, `heard_syllables` text-only, `hit_count`, `status`).
- Constrained LLM JSON response schema: `{span_id: str, action: "select"|"keep"|"guess", word: str|null, rationale: str}`.

### 4.2 API Contracts & Error Envelopes
- `POST /api/v1.0/hopro/meetings/{id}/normalize/`: `200 {normalized_count, ambiguous_count}`.
- `POST /api/v1.0/hopro/meetings/{id}/review-marked/`: `200 {selected, kept, llm_guesses, rejected_invalid, fallback_used}`.
- `GET /api/v1.0/hopro/me/pending-words/?meeting_id=`: `200 {items[<=10], expired_count}`.
- `POST /api/v1.0/hopro/marked-words/{id}/resolve/`: `{chosen_word, is_term_confirmation?, term_id?}` → `200 {status: "confirmed", profile_updated: bool, pending_reading_id?}` | `403`, `410 PENDING_WORD_EXPIRED`.

### 4.3 UI States & Accessibility
- `PAGE-018` (`E30–E31`): Animated 4-step pipeline progress, fallback notice if LLM timed out, and Draft Ready CTA.
- `PAGE-019` (`F1–F8`): Mobile-first & desktop responsive queue, 24h countdown, sentence card with highlighted word, `.aud` snippet playback, radio candidates + custom input, completion (`F6`), empty (`F7`), and 24h expired (`F8`) states.

### 4.4 Pluggable AI Adapter (`ConstrainedLLMReviewAdapter`)
- `HOPRO_AI_MODE=mock`: Returns deterministic `select`, `keep`, and `guess` (`LLM đoán`) results, plus test hooks to simulate out-of-list hallucination and timeout fallback (`AC-056`, `AC-062`).
- `HOPRO_AI_MODE=live`: Calls local `Qwen3.5-4B` OpenAI-compatible endpoint with strict JSON schema constrained to marked spans + ±2 sentence context + meeting term list.

---

## 5. Security, Privacy & KB Impact Controls

- Cross-speaker resolution blocked (`403 Forbidden` if `request.user` is neither the segment speaker nor the meeting's assigned Secretary).
- Audio snippet playback uses authenticated `GET /api/v1.0/hopro/audio/{id}/snippet/` returning `410 AUDIO_DELETED` after retention expiry.
- Zero transcript content logged during LLM errors or fallbacks (`NFR-008`).

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive post-meeting normalization, LLM review, and pending-word spec in docs/ba.
Evidence required: Unit/integration tests for AC-053..AC-062.
```

---

## 6. Testing Strategy & Quality Gates

- Summary tests (`src/summary/tests/test_hopro_post_meeting.py`): `"chín mươi lăm phần trăm"` → `"95%"`, `"mười hai phẩy năm bar"` → `"12,5 bar"`, `"hai tỷ tám"` → `còn nghi`, out-of-list `select` rejection, `LLM đoán` tagging, timeout fallback.
- Backend tests (`src/backend/hopro/tests/test_pending_words.py`): max-10 cap, 24h `410` expiry + escalation, atomic propagation to `ho_so_giong` and `cach_doc_hoc_duoc`, anti-self-training assertion, cross-user `403`.
- Frontend tests (`src/frontend/src/features/hopro/post_meeting/__tests__/`): `F1–F8` states and `E30–E31` transitions.

---

## 7. Migration & Rollback Strategy

- Forward: Additive Celery tasks and `src/summary/summary/hopro/` module; zero changes to existing `summary` v2 endpoints.
- Rollback: Disable HopRo post-meeting Celery tasks and unmount `/api/v2/hopro/` without affecting upstream `summary` service.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E06
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: ca2ec15e9beee4adc25b7729ac63f9b7386c5c49690326d786199456b20283eb
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
