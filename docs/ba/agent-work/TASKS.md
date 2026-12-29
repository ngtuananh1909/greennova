# TASKS.md — HopRo - BSR05

- **Project:** HopRo (`hopro-bsr05`)
- **Monorepo:** `greennova` (`backend`, `frontend`, `agents`, `summary`, `docs`)
- **Team Members:** `huy` (Tech Lead), `billy` (Fullstack), `fyxh` (Fullstack), `hoang` (AI Engineer)
- **Last Updated:** 2026-12-29

---

## Epic E01 — Dual Authentication, Account Governance & RBAC

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E01-001 | docs | Draft and approve SPEC-E01 (Dual Auth, Account Governance & RBAC) | — | SPEC-E01 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E01-001.md) |
| TASK-E01-002 | backend | Scaffold additive hopro Django app, HoproUserProfile, OIDC preservation & Employee ID auth with 5-attempt lockout and forced password change | TASK-E01-001 | SPEC-E01 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E01-002.md) |
| TASK-E01-003 | backend | Implement 4-role RBAC permissions, Admin content isolation, Admin Account CRUD & user preferences API | TASK-E01-002 | SPEC-E01 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E01-003.md) |
| TASK-E01-004 | frontend | Build responsive Login, Change Password, Account & Font-Scale, Admin Accounts pages & role route guards | TASK-E01-003, TASK-E08-002 | SPEC-E01 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E01-004.md) |
| TASK-E01-005 | backend | Verify E01 dual auth, lockout, forced password change, Admin isolation & zero OIDC regression | TASK-E01-004 | SPEC-E01 | C | 📥 BACKLOG | huy | huy | billy, fyxh | — | — | — | 2026-12-29 | [brief](tasks/TASK-E01-005.md) |

## Epic E02 — Voice Consent, 13-Group Enrollment & Personal Voice Profile

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E02-001 | docs | Draft and approve SPEC-E02 (Voice Consent, 13-Group Enrollment & Personal Voice Profile) | TASK-E01-001 | SPEC-E02 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E02-001.md) |
| TASK-E02-002 | backend | Implement ConsentRecord, VoiceProfileGroup, 13-group Bayesian formula, adaptive Round 1-2 enrollment API & immediate profile deletion | TASK-E02-001, TASK-E01-003 | SPEC-E02 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E02-002.md) |
| TASK-E02-003 | backend | Implement pluggable EnrollmentScorerAdapter (mock + live contract) and RMS volume validation | TASK-E02-001 | SPEC-E02 | B | 📥 BACKLOG | huy | hoang | — | — | — | — | 2026-12-29 | [brief](tasks/TASK-E02-003.md) |
| TASK-E02-004 | frontend | Build Participant Home, Voice Consent & Mic Check, 13-Sentence/Round 2 Enrollment & Personal Voice Profile pages | TASK-E02-002, TASK-E02-003, TASK-E08-002 | SPEC-E02 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E02-004.md) |
| TASK-E02-005 | backend | Verify E02 consent evidence, adaptive 13-39 sentence enrollment, RMS check & permanent voice profile deletion | TASK-E02-004 | SPEC-E02 | C | 📥 BACKLOG | huy | huy | billy, hoang | — | — | — | 2026-12-29 | [brief](tasks/TASK-E02-005.md) |

## Epic E03 — Meeting Lifecycle, Document Ingestion & Per-Meeting Terminology

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E03-001 | docs | Draft and approve SPEC-E03 (Meeting Lifecycle, Document Ingestion & Per-Meeting Terminology) | TASK-E01-001 | SPEC-E03 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E03-001.md) |
| TASK-E03-002 | backend | Implement HoproMeeting (1:1 core.Room), MeetingParticipant, 20MB document parser, MeetingTermOverride & meeting CRUD/cancel APIs | TASK-E03-001, TASK-E01-003 | SPEC-E03 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E03-002.md) |
| TASK-E03-003 | backend | Implement join-time personalized reading expansion (p >= 0.6 in-memory per track) & meeting document trigram LM blending | TASK-E03-002, TASK-E02-002 | SPEC-E03 | B | 📥 BACKLOG | huy | hoang | — | — | — | — | 2026-12-29 | [brief](tasks/TASK-E03-003.md) |
| TASK-E03-004 | frontend | Build Meetings Dashboard, Meeting Detail, Participant Preview & responsive 3-Step Create Meeting Wizard | TASK-E03-002, TASK-E08-002 | SPEC-E03 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E03-004.md) |
| TASK-E03-005 | backend | Verify E03 meeting wizard, 20MB document extraction, per-meeting terms & join-time personalized expansion | TASK-E03-003, TASK-E03-004 | SPEC-E03 | C | 📥 BACKLOG | huy | huy | billy, hoang | — | — | — | 2026-12-29 | [brief](tasks/TASK-E03-005.md) |

## Epic E04 — Consent Lobby, Live Meeting Room & In-Room Audio Deduplication

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E04-001 | docs | Draft and approve SPEC-E04 (Consent Lobby, Live Meeting Room & In-Room Audio Deduplication) | TASK-E03-001 | SPEC-E04 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E04-001.md) |
| TASK-E04-002 | backend | Implement recording consent gate, LiveKit join token with E2EE guard, Secretary recording lifecycle, live conclusion marking & disconnect alerts | TASK-E04-001, TASK-E03-003 | SPEC-E04 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E04-002.md) |
| TASK-E04-003 | agents | Implement hopro_transcriber extending multi_user_transcriber with +/-300ms alignment, >=60% overlap SNR deduplication & overlap tagging | TASK-E04-001, TASK-E03-003 | SPEC-E04 | B | 📥 BACKLOG | huy | hoang | — | — | — | — | 2026-12-29 | [brief](tasks/TASK-E04-003.md) |
| TASK-E04-004 | frontend | Build Pre-Join Consent Lobby & 5s Mic Test, HopRo Dark Live Room (Mobile + Desktop + Leave/Ended) & Secretary Live Console | TASK-E04-002, TASK-E08-002 | SPEC-E04 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E04-004.md) |
| TASK-E04-005 | agents | Verify E04 consent gate, E2EE guard, +/-300ms deduplication, Secretary recording lifecycle & disconnect recovery | TASK-E04-003, TASK-E04-004 | SPEC-E04 | C | 📥 BACKLOG | huy | huy | hoang, fyxh | — | — | — | 2026-12-29 | [brief](tasks/TASK-E04-005.md) |

## Epic E05 — Real-Time ASR, Phonetic Correction & 5 Post-ASR Detectors

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E05-001 | docs | Draft and approve SPEC-E05 (Real-Time ASR, Phonetic Correction & 5 Post-ASR Detectors) | TASK-E04-001 | SPEC-E05 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E05-001.md) |
| TASK-E05-002 | agents | Implement pluggable LiveASRAdapter (mock + live), PhoneticScorerAdapter (Delta formula + guardrails) & PostASRDetectorAdapter (D1-D5 + span merging) | TASK-E05-001, TASK-E04-003 | SPEC-E05 | B | 📥 BACKLOG | huy | hoang | — | — | — | — | 2026-12-29 | [brief](tasks/TASK-E05-002.md) |
| TASK-E05-003 | backend | Implement TranscriptSegment, SpecialSpan, MarkedWord persistence & authorized WebSocket live push (4403 guard) | TASK-E05-001, TASK-E04-002 | SPEC-E05 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E05-003.md) |
| TASK-E05-004 | frontend | Build dual-channel word provenance popovers, live WS transcript hook & desktop transcript search in Live Room and Console | TASK-E05-003, TASK-E04-004 | SPEC-E05 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E05-004.md) |
| TASK-E05-005 | agents | Verify E05 mock/live ASR contract, 13-group phonetic thresholds, D1-D5 span merging, WS 4403 guard & popover/search UX | TASK-E05-002, TASK-E05-004 | SPEC-E05 | C | 📥 BACKLOG | huy | huy | hoang, billy | — | — | — | 2026-12-29 | [brief](tasks/TASK-E05-005.md) |

## Epic E06 — Post-Meeting Pipeline: Normalization, Constrained LLM Review & Participant Word Confirmation

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E06-001 | docs | Draft and approve SPEC-E06 (Post-Meeting Pipeline & Participant Word Confirmation) | TASK-E05-001 | SPEC-E06 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E06-001.md) |
| TASK-E06-002 | summary | Implement deterministic luat so normalizer and pluggable ConstrainedLLMReviewAdapter (mock + live Qwen3.5-4B, candidate validator & LLM doan tagging) | TASK-E06-001, TASK-E05-003 | SPEC-E06 | B | 📥 BACKLOG | huy | hoang | — | — | — | — | 2026-12-29 | [brief](tasks/TASK-E06-002.md) |
| TASK-E06-003 | backend | Implement post-meeting Celery orchestration with LLM fallback, participant pending-word queue (max 10, 24h TTL) & atomic word resolution propagation | TASK-E06-002 | SPEC-E06 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E06-003.md) |
| TASK-E06-004 | frontend | Build Post-Meeting Processing & Draft Ready screen and responsive Participant Pending Words UI with audio snippet playback | TASK-E06-003, TASK-E08-002 | SPEC-E06 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E06-004.md) |
| TASK-E06-005 | summary | Verify E06 luat so rules, constrained LLM candidate validation, anti-self-training guardrail, max-10/24h TTL & graceful fallback | TASK-E06-004 | SPEC-E06 | C | 📥 BACKLOG | huy | huy | hoang, billy | — | — | — | 2026-12-29 | [brief](tasks/TASK-E06-005.md) |

## Epic E07 — Meeting Minutes Drafting, Cross-Check, Approval, Signing & Export

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E07-001 | docs | Draft and approve SPEC-E07 (Minutes Drafting, Cross-Check, Approval, Signing & Export) | TASK-E06-001 | SPEC-E07 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E07-001.md) |
| TASK-E07-002 | summary | Implement pluggable MinutesDraftAdapter (mock + live Qwen3.5-4B) enforcing conclusion segment links & automated cross-check mismatch highlighter | TASK-E07-001, TASK-E06-002 | SPEC-E07 | B | 📥 BACKLOG | huy | hoang | — | — | — | — | 2026-12-29 | [brief](tasks/TASK-E07-002.md) |
| TASK-E07-003 | backend | Implement MeetingMinutes optimistic locking, AI watermark, LLM doan send-gate, Chair sign/return APIs & docx/pdf export with audio-deleted state | TASK-E07-002, TASK-E06-003 | SPEC-E07 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E07-003.md) |
| TASK-E07-004 | frontend | Build Secretary Minutes Review Desk with LLM doan/luat so Provenance Panel and responsive Mobile + Desktop Chair Signing Desk | TASK-E07-003, TASK-E08-002 | SPEC-E07 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E07-004.md) |
| TASK-E07-005 | backend | Verify E07 conclusion linking, cross-check mismatch, LLM doan gate, optimistic locking, Chair sign/return & docx/pdf export | TASK-E07-004 | SPEC-E07 | C | 📥 BACKLOG | huy | huy | billy, fyxh | — | — | — | 2026-12-29 | [brief](tasks/TASK-E07-005.md) |

## Epic E08 — Administration: Terminology, Self-Learning Queue, Templates, Retention & Design System

| Task | Repo | Description | Depends on | Spec | Gate | Status | Lead | Assignee | Support | Branch | Audit status | Test evidence | Updated | Details |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TASK-E08-001 | docs | Draft and approve SPEC-E08 (Admin Governance, Self-Learning Queue, Retention & Design System) | — | SPEC-E08 | A | ✅ APPROVED | huy | huy | billy | — | — | Gate A approved (billy) | 2026-12-29 | [brief](tasks/TASK-E08-001.md) |
| TASK-E08-002 | frontend | Map canonical hopro.css tokens into panda.config.ts, bundle local Be Vietnam Pro & Tinos fonts, add vi locale, Design System Showcase & Flow Reference | TASK-E08-001 | SPEC-E08 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E08-002.md) |
| TASK-E08-003 | backend | Implement Admin Terminology CRUD + Excel import, Self-Learning Pending-Readings Queue, Units CRUD, docx Template validator & Hourly Encrypted Audio Deletion Beat job | TASK-E08-001, TASK-E01-003 | SPEC-E08 | B | 🟡 REVIEW | huy | billy | — | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static/compileall OK; pytest pending | 2026-12-29 | [brief](tasks/TASK-E08-003.md) |
| TASK-E08-004 | frontend | Build Admin Terminology & Units UI, Self-Learning Pending-Readings Queue tab, Word Templates UI & Audio Retention Policy/Log UI | TASK-E08-002, TASK-E08-003 | SPEC-E08 | B | 🟡 REVIEW | huy | fyxh | billy | feat/hopro-fe-be-batch | PASS_WITH_WARNINGS (Neon-Medium) | static scans OK; npm pending | 2026-12-29 | [brief](tasks/TASK-E08-004.md) |
| TASK-E08-005 | backend | Verify E08 Admin CRUD, self-learning approve/reject, docx template validation, hourly audio deletion, offline token audit & full make test zero-regression gate | TASK-E08-004, TASK-E07-005 | SPEC-E08 | C | 📥 BACKLOG | huy | huy | billy, fyxh, hoang | — | — | — | 2026-12-29 | [brief](tasks/TASK-E08-005.md) |
