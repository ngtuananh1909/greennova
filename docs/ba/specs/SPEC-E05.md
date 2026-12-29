# SPEC-E05 — Real-Time ASR, Phonetic Correction & 5 Post-ASR Detectors

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E05 |
| **Epic** | E05 — Real-Time ASR, Phonetic Correction & 5 Post-ASR Detectors |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | SPEC-E04 |
| **Linked Requirements** | BR-008, BR-011, BR-014, BR-015, BR-021, BR-023, BR-024, FR-022, FR-023, FR-024, FR-025, FR-026, NFR-001, NFR-008, NFR-010, NFR-014, NFR-015 |
| **Linked Tasks** | TASK-E05-001, TASK-E05-002, TASK-E05-003, TASK-E05-004, TASK-E05-005 |
| **Linked Acceptance Criteria** | AC-043, AC-044, AC-045, AC-046, AC-047, AC-048, AC-049, AC-050, AC-051, AC-052 |

---

## 1. Problem and Scope

### Problem Statement
During live BSR meetings, HopRo must transcribe per-speaker audio tracks via a pluggable ASR adapter (`HOPRO_AI_MODE=mock|live`), apply 13-group Quảng Ngãi phonetic correction with strict mathematical thresholds and guardrails, run 5 post-ASR detectors (merging overlapping spans), push real-time segments and word markings over an authorized WebSocket (keeping spoken numbers raw during live speech), and display interactive dual-channel word provenance popovers and full-text search in the UI.

### In Scope
1. Pluggable `LiveASRAdapter` (`mock` scripted BSR fixtures + `live` Silero VAD 15–20s chunking + Gipformer 1.5 / `sherpa-onnx` hotword biasing) outputting timestamps, SNR, and up to 8 N-best hypotheses (`FR-022`).
2. `PhoneticScorerAdapter` evaluating `Δ = [ln P(S1) − ln P(S0)] + λ ln p` (`λ = 1.0`, initial threshold `2.0`), enforcing `p < 0.2` (ignore), `0.2 ≤ p < 0.6` (`còn nghi`), `p ≥ 0.6` + `Δ > threshold` (`đã đổi`), preserving original word, capping candidates at 3, never inventing words, and skipping known terms / English spans (`FR-023`).
3. `PostASRDetectorAdapter` executing D1 (fuzzy term, 1-syllable tolerance), D2 (≥2 consecutive VI/EN letter names including merged forms), D3 (8-best disagreement), D4 (low trigram LM probability), and D5 (numbers, *"phẩy"*, *"phần trăm"*, dates, admin units), merging overlapping hits into a single `SpecialSpan` (`doan_dac_biet`) (`FR-024`).
4. Backend persistence (`TranscriptSegment`, `SpecialSpan`, `MarkedWord`) and authorized WebSocket live push (`WS /ws/hopro/meetings/{id}/live/` rejecting unauthorized/Admin clients with close code `4403`) while keeping spoken numbers raw (`FR-025`).
5. Frontend dual-channel `.wd` highlights (`.wd.doi`, `.wd.nghi`, `.wd.llm`, `.wd.lech`, `.wd.ok`), interactive provenance popover (`máy / luật số / LLM / người nói`), and desktop transcript search (`.ln.hit`) (`FR-026`).

### Out of Scope
1. Post-meeting deterministic number normalization (`luật số`) and constrained LLM review (`SPEC-E06`).
2. Minutes drafting and cross-check (`SPEC-E07`).

### Assumptions & Risks
- **A1**: In `HOPRO_AI_MODE=mock`, `LiveASRAdapter` emits deterministic BSR Vietnamese fixtures (`"e-rờ ép xê xê"`, `"họp cúi tháng"`, `"sắt đao"`, `"chín mươi lăm phần trăm"`, `"hai tỷ tám"`) with 8-best hypotheses so every detector and badge is exercised end-to-end.
- **Risk 1**: Live ASR timeout on a noisy audio chunk could stall a meeting stream. *Mitigation*: Catch adapter exceptions per chunk, log content-free error code, flag segment `asr_error`, and continue processing subsequent chunks (`AC-044`).

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `agents` (`src/agents`) | Adds `src/agents/hopro_adapters/` (`asr.py`, `phonetic.py`, `detectors.py`, `registry.py`) wired into `src/agents/hopro_transcriber.py`. |
| `backend` (`src/backend`) | Adds `channels` + `channels-redis` dependencies to `src/backend/pyproject.toml` and additive ASGI routing in `src/backend/meet/asgi.py` (preserving existing HTTP views); adds `TranscriptSegment` (`doan`), `SpecialSpan` (`doan_dac_biet`), `MarkedWord` (`tu_danh_dau`) in `src/backend/hopro/models.py`; internal ingest endpoint & Django Channels consumer `src/backend/hopro/consumers.py` (`WS /ws/hopro/meetings/{id}/live/`). |
| `frontend` (`src/frontend`) | Adds `src/frontend/src/features/hopro/transcript/` (`useLiveTranscriptWS`, `WordProvenancePopover`, `TranscriptSearchBar`, `TranscriptSegmentRow`) embedded in `PAGE-010`, `PAGE-011`, `PAGE-017`. |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `SPEC-E05.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Live Raw-Number Invariant (BR-015)**: Live WebSocket segments MUST preserve raw spoken numbers (e.g., `"chín mươi lăm phần trăm"`); `luật số` runs strictly post-meeting.
- **WebSocket Authorization**: `WS /ws/hopro/meetings/{id}/live/` checks Django session + `HasMeetingContentAccess`; unauthenticated users or uninvited `Admin` accounts are closed immediately with code `4403`.
- **Phonetic Guardrails (BR-011)**: Never auto-replace when `p < 0.6`; never exceed 3 candidate replacements; never overwrite `original_word`; skip syllables already tagged `known_term` or `english_or_proper_noun`.

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `TranscriptSegment` (`hopro_doan`): `id`, `meeting`, `speaker`, `start_ms`, `end_ms`, `snr_db`, `is_overlap`, `nbest_hypotheses` (JSONB, max 8), `raw_text`, `final_text`, `audio_ref` (FK `MeetingAudio`, `SET_NULL`), `asr_error` (bool).
- `SpecialSpan` (`hopro_doan_dac_biet`): `id`, `segment`, `char_start`, `char_end`, `span_types` (JSONB array of D1–D5 types), `signals` (JSONB), `score`, `resolution_text`, `resolved_by`.
- `MarkedWord` (`hopro_tu_danh_dau`): `id`, `segment`, `char_start`, `char_end`, `original_word`, `replacement_word`, `candidates` (JSONB, max 3), `phonetic_group_id` (1..13 nullable), `delta_score`, `status` (`changed|uncertain|llm_guess|confirmed|rejected`), `changed_by` (`machine|rule|llm|speaker|secretary`), `assigned_to_speaker`, `expires_at`.

### 4.2 API & WebSocket Contracts
- `WS /ws/hopro/meetings/{id}/live/`: Server pushes JSON `{type: "segment"|"conclusion"|"disconnect"|"status", payload: {...}}`. Close code `4403` on unauthorized connection.
- Internal Agent → Backend ingest: `POST /api/v1.0/hopro/internal/meetings/{id}/segments/` (authenticated via shared internal service token) persists `doan` + `doan_dac_biet` + `tu_danh_dau` and broadcasts over Redis Channels.

### 4.3 UI States & Accessibility
- Dual-channel `.wd` tokens from `DESIGN.md`: background tint + underline/badge so color-blind users distinguish `.wd.doi`, `.wd.nghi`, `.wd.llm`, `.wd.lech`, `.wd.ok`.
- Clicking any marked word opens an accessible `react-aria-components` Popover (`D3`/`D4`/`D16`) with original word, replacement, candidate options, and provenance tag.
- Desktop transcript search (`D15`) highlights matching lines with `.ln.hit` and supports keyboard Next/Previous navigation.

### 4.4 Pluggable AI Adapter Contracts (`HOPRO_AI_MODE=mock|live`)
- `LiveASRAdapter.transcribe_chunk(audio_pcm, speaker_id, hotwords) -> ASRSegmentResult(raw_text, nbest: list[str], snr_db, start_ms, end_ms)`
- `PhoneticScorerAdapter.score_segment(segment, speaker_profile, meeting_lm) -> list[MarkedWordCandidate]`
- `PostASRDetectorAdapter.detect_spans(segment, meeting_terms, units, meeting_lm) -> list[MergedSpecialSpan]`

---

## 5. Security, Privacy & KB Impact Controls

- Zero transcript or speech strings in agent, Celery, or Django logs (`NFR-008`).
- Internal ingest endpoint restricted to internal network + service bearer token.

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive real-time ASR, phonetic, and detector spec in docs/ba.
Evidence required: Unit/integration tests for AC-043..AC-052.
```

---

## 6. Testing Strategy & Quality Gates

- Agent tests (`src/agents/tests/test_hopro_pipeline.py`): mock ASR 8-best output, ASR error fault tolerance, exact `Δ` math (`p=0.93` → `đã đổi`, `p=0.36` → `còn nghi`, `p=0.17` → ignore, known-term skip), D1–D5 detectors + overlapping span merge.
- Backend tests (`src/backend/hopro/tests/test_live_ws.py`): WS broadcast with raw numbers intact, `4403` rejection for unauthenticated/Admin clients.
- Frontend tests (`src/frontend/src/features/hopro/transcript/__tests__/`): popover provenance rendering, `.ln.hit` search highlighting & navigation.

---

## 7. Migration & Rollback Strategy

- Forward: Additive migration creating `hopro_doan`, `hopro_doan_dac_biet`, `hopro_tu_danh_dau`.
- Rollback: Reverse migration drops only these 3 tables; `src/agents/multi_user_transcriber.py` untouched.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E05
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: e2a7a87a09b2e7aa1bb2cacb685e46099fa5db8e32c0fbe476e073bcfa504b73
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
