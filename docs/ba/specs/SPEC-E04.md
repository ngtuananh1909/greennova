# SPEC-E04 — Consent Lobby, Live Meeting Room & In-Room Audio Deduplication

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E04 |
| **Epic** | E04 — Consent Lobby, Live Meeting Room & In-Room Audio Deduplication |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | SPEC-E03 |
| **Linked Requirements** | BR-001, BR-005, BR-006, BR-007, BR-012, BR-020, BR-024, FR-016, FR-017, FR-018, FR-019, FR-020, FR-021, NFR-004, NFR-009, NFR-010, NFR-011, NFR-012, NFR-014 |
| **Linked Tasks** | TASK-E04-001, TASK-E04-002, TASK-E04-003, TASK-E04-004, TASK-E04-005 |
| **Linked Acceptance Criteria** | AC-031, AC-032, AC-033, AC-034, AC-035, AC-036, AC-037, AC-038, AC-039, AC-040, AC-041, AC-042 |

---

## 1. Problem and Scope

### Problem Statement
Before entering any recorded HopRo meeting, every participant must grant explicit un-prechecked recording consent and pass a 5-second microphone check. Inside the meeting, HopRo must extend `suitenumerique/meet`'s LiveKit room with a dark meeting surface (`#16181d`), deduplicate overlapping in-room microphones (`±300 ms`, `≥ 60%` overlap, higher-SNR selection or `nói chồng` overlap labeling), enforce anti-feedback speaker muting, and equip the Secretary with a live recording & conclusion-marking console.

### In Scope
1. Pre-Join Recording Consent Lobby & 5-second mic test (`FR-016`, `PAGE-009`), blocking LiveKit publish-audio tokens without consent (`403 RECORDING_CONSENT_REQUIRED`).
2. Existing `suitenumerique/meet` E2EE guard preservation (`409 E2EE_INCOMPATIBLE` when `room.is_encrypted=True`).
3. HopRo Dark Live Room (`#16181d`, `#4fc07a` active speaker ring) on Mobile (`PAGE-010`) and Desktop (`PAGE-011`, `PAGE-012`) with mute, device picker, screen share, raise hand, leave/ended states, and collapsible transcript/conclusions/participants panels.
4. In-room audio deduplication in `src/agents/hopro_transcriber.py` extending `multi_user_transcriber.py` (`±300 ms` alignment, `≥ 60%` overlap clustering, SNR selection vs `nói chồng` tagging) plus single designated remote-playback device enforcement (`FR-018`).
5. Secretary Live Console (`PAGE-017`) with Start / Pause / Resume / End recording lifecycle (`FR-019`), live conclusion marking with assignee/due date (`FR-020`), uncertain-only filter, and disconnect/late-join recovery (`FR-021`).

### Out of Scope
1. ASR model inference, 13-group phonetic scoring, and 5 post-ASR detectors (`SPEC-E05`).
2. Post-meeting normalization and minutes drafting (`SPEC-E06`, `SPEC-E07`).

### Assumptions & Risks
- **A1**: `src/agents/multi_user_transcriber.py` and `metadata_collector.py` remain untouched; `hopro_transcriber.py` composes/subclasses them additively.
- **Risk 1**: Acoustic echo in `in_room` meetings if multiple devices unmute speakers. *Mitigation*: Frontend forces `audioOutputMuted=true` on all `in_room`/`hybrid` local devices except at most 1 device explicitly flagged `is_remote_playback_device=True`.

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `backend` (`src/backend`) | Adds `MeetingAudio` (`am_thanh`), `MeetingConclusion` (`ket_luan`) in `src/backend/hopro/models.py`; `src/backend/hopro/views/live_room.py` (`consent`, `join`, `start`, `pause`, `resume`, `end`, `conclusion`). |
| `agents` (`src/agents`) | Preserves `multi_user_transcriber.py` & `metadata_collector.py`. Adds `src/agents/hopro_transcriber.py` and `src/agents/hopro_dedup.py` (±300ms / ≥60% overlap SNR deduplicator). |
| `frontend` (`src/frontend`) | Extends LiveKit room components additively in `src/frontend/src/features/hopro/room/` (`ConsentLobbyPage`, `LiveRoomMobile`, `LiveRoomDesktop`, `SecretaryConsolePage`). |
| `docs` (`docs/ba`) | `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `SPEC-E04.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Mandatory Consent Gate (BR-007)**: `POST /api/v1.0/hopro/meetings/{id}/join/` requires `MeetingParticipant.has_consented=True` and an active `ConsentRecord(purpose='meeting_recording', meeting=M)`; otherwise returns `403 RECORDING_CONSENT_REQUIRED`.
- **E2EE Preservation (BR-001)**: If linked `core.Room` has E2EE active, `join/` and `start/` reject HopRo server-side recording with `409 E2EE_INCOMPATIBLE`.
- **Recording State Machine**: `scheduled → live → paused ↔ live → processing` (triggered on `end/`, which enqueues the post-meeting Celery chain). Only assigned `Secretary` may invoke `start/pause/resume/end` (`403` for `Chair`/`Participant`/`Admin`).
- **Deduplication Invariant (BR-012)**:
  - Align per-speaker audio segments within `±300 ms`.
  - Cluster segments with temporal overlap `≥ 60%`.
  - If normalized transcript similarity ≥ threshold (e.g., ≥ 0.75 token overlap), keep only the highest-SNR stream attributed to its account owner.
  - Otherwise keep both segments labeled `is_overlap=True` (`nói chồng`).

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `MeetingAudio` (`hopro_am_thanh`): `id`, `meeting`, `user`, `file_key` (S3 encrypted), `duration_ms`, `size_bytes`, `delete_at`, `deleted_at`, `status` (`active|deleted|delete_failed`).
- `MeetingConclusion` (`hopro_ket_luan`): `id`, `meeting`, `content`, `assignee` (nullable FK `User`), `due_date` (nullable Date), `source_segment_ids` (JSONB array, `len >= 1`), `created_by`, `order_index`.

### 4.2 API Contracts & Error Envelopes
- `POST /api/v1.0/hopro/meetings/{id}/consent/`: `{granted: true, consent_version}` → `201 {has_consented: true}`.
- `POST /api/v1.0/hopro/meetings/{id}/join/`: `{device_type, is_remote_playback_device?}` → `200 {livekit_url, token, expanded_term_count, meeting_status}` | `403 RECORDING_CONSENT_REQUIRED`, `409 E2EE_INCOMPATIBLE`.
- `POST /api/v1.0/hopro/meetings/{id}/start|pause|resume|end/`: Assigned `Secretary` only → `200 {status}` (`end` returns `202 {status: "processing", job_id}`).
- `POST /api/v1.0/hopro/segments/{id}/conclusion/`: Assigned `Secretary` only `{content, assignee_id?, due_date?}` → `201 {id, source_segment_ids}`.

### 4.3 UI States & Accessibility
- Pages: `PAGE-009` (`C2–C10`), `PAGE-010` (`D1–D10`), `PAGE-011` (`D11–D22`), `PAGE-012` (`D23–D24`), `PAGE-017` (`E21–E29`).
- Dark surface (`#16181d`) with accessible high-contrast controls, 48px primary tap targets, offline banner (`D9`), Secretary participant disconnect alert (`E27`), late-join notice (`C7`), and end-recording confirmation (`E29`).

### 4.4 Agent Deduplication Module (`src/agents/hopro_dedup.py`)
- Pure Python deterministic deduplicator with unit-testable `deduplicate_window(segments: list[SpeakerSegment]) -> list[SpeakerSegment]` implementing the exact `±300 ms` alignment and `≥ 60%` overlap clustering rules.

---

## 5. Security, Privacy & KB Impact Controls

- LiveKit tokens issued by `join/` scope audio publish grants strictly to consented participants.
- Recording audio files are uploaded encrypted to Garage S3 with `delete_at` inherited from `HoproMeeting.audio_delete_at`.

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Additive live room and agent deduplication spec in docs/ba.
Evidence required: Unit/integration tests for AC-031..AC-042.
```

---

## 6. Testing Strategy & Quality Gates

- Backend tests (`src/backend/hopro/tests/test_live_room.py`): consent gate, E2EE `409`, Secretary-only lifecycle transitions, live conclusion creation.
- Agent tests (`src/agents/tests/test_hopro_dedup.py`): 4-device identical-speech SNR deduplication (zero duplicates), 2-device distinct-speech `nói chồng` preservation, remote-speaker bypass.
- Frontend tests (`src/frontend/src/features/hopro/room/__tests__/`): consent lobby states, offline reconnect banner, Secretary console filters and modals.

---

## 7. Migration & Rollback Strategy

- Forward: Additive migration creating `hopro_am_thanh` and `hopro_ket_luan`; additive agent entrypoint `hopro_transcriber.py`.
- Rollback: Reverse migration drops only new tables; `multi_user_transcriber.py` remains untouched.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E04
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: 6efa1c7b109386591b4e328a2e8f5b339b90cfdef05d4c94e8b46b851c3e9dff
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
