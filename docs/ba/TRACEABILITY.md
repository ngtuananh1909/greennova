# Traceability Matrix — HopRo (BSR05)

- **Project:** HopRo (`hopro-bsr05`)
- **Version:** 1.0 (Stage B — Complete Bidirectional Traceability)
- **Date:** 2026-12-29
- **Coverage Summary:** `24 / 24` Business Rules (`BR-001..BR-024`) | `42 / 42` Functional Requirements (`FR-001..FR-042`) | `16 / 16` Non-Functional Requirements (`NFR-001..NFR-016`) | `84 / 84` Acceptance Criteria (`AC-001..AC-084`) | `30 / 30` Pages (`PAGE-001..PAGE-030`) | `8 / 8` Specs (`SPEC-E01..SPEC-E08`) | `40` Tasks (`TASK-E01-001..TASK-E08-005`)

---

## 1. Functional Requirements Traceability (`FR-001` – `FR-042`)

| Req ID | Type | Summary | Acceptance Criteria | Pages | Epic Spec | Tasks |
|---|---|---|---|---|---|---|
| FR-001 | FR | Preserve Keycloak OIDC Authentication | AC-001, AC-002 | PAGE-001 | SPEC-E01 | TASK-E01-001, TASK-E01-002, TASK-E01-004, TASK-E01-005 |
| FR-002 | FR | Employee ID + Password Login & 5-Attempt Lockout | AC-003, AC-004 | PAGE-001 | SPEC-E01 | TASK-E01-001, TASK-E01-002, TASK-E01-004, TASK-E01-005 |
| FR-003 | FR | Forced First-Login Password Change | AC-005, AC-006 | PAGE-002 | SPEC-E01 | TASK-E01-001, TASK-E01-002, TASK-E01-004, TASK-E01-005 |
| FR-004 | FR | 4-Role RBAC & Least-Privilege Enforcement | AC-007, AC-008 | PAGE-022, PAGE-024 | SPEC-E01 | TASK-E01-001, TASK-E01-003, TASK-E01-004, TASK-E01-005 |
| FR-005 | FR | Admin Account CRUD & User Font-Scale Preference | AC-009, AC-010 | PAGE-003, PAGE-024 | SPEC-E01 | TASK-E01-001, TASK-E01-003, TASK-E01-004, TASK-E01-005 |
| FR-006 | FR | Participant Home & Onboarding Status | AC-011, AC-012 | PAGE-004 | SPEC-E02 | TASK-E02-001, TASK-E02-004, TASK-E02-005 |
| FR-007 | FR | Voice Consent Screen & Evidence Logging | AC-013, AC-014 | PAGE-005 | SPEC-E02 | TASK-E02-001, TASK-E02-002, TASK-E02-004, TASK-E02-005 |
| FR-008 | FR | Browser Microphone Permission & Audio Level Check | AC-015, AC-016 | PAGE-005, PAGE-006 | SPEC-E02 | TASK-E02-001, TASK-E02-003, TASK-E02-004, TASK-E02-005 |
| FR-009 | FR | 13-Sentence Round 1 & Adaptive Round 2 Enrollment | AC-017, AC-018 | PAGE-006 | SPEC-E02 | TASK-E02-001, TASK-E02-002, TASK-E02-003, TASK-E02-004, TASK-E02-005 |
| FR-010 | FR | Voice Profile Detail, Re-Enrollment & Permanent Deletion | AC-019, AC-020 | PAGE-007 | SPEC-E02 | TASK-E02-001, TASK-E02-002, TASK-E02-004, TASK-E02-005 |
| FR-011 | FR | Meeting List, Filtering, Detail & Cancellation | AC-021, AC-022 | PAGE-008, PAGE-013, PAGE-014 | SPEC-E03 | TASK-E03-001, TASK-E03-002, TASK-E03-004, TASK-E03-005 |
| FR-012 | FR | 3-Step Responsive Create-Meeting Wizard | AC-023, AC-024 | PAGE-015, PAGE-030 | SPEC-E03 | TASK-E03-001, TASK-E03-002, TASK-E03-004, TASK-E03-005 |
| FR-013 | FR | Meeting Document Upload & Automated Term Extraction | AC-025, AC-026 | PAGE-016 | SPEC-E03 | TASK-E03-001, TASK-E03-002, TASK-E03-004, TASK-E03-005 |
| FR-014 | FR | Per-Meeting Terminology Review & Invite Dispatch | AC-027, AC-028 | PAGE-014, PAGE-016 | SPEC-E03 | TASK-E03-001, TASK-E03-002, TASK-E03-004, TASK-E03-005 |
| FR-015 | FR | Join-Time Personalized Reading Expansion & LM Blending | AC-029, AC-030 | PAGE-009 | SPEC-E03 | TASK-E03-001, TASK-E03-003, TASK-E03-005 |
| FR-016 | FR | Pre-Join Recording Consent Gate & 5-Second Mic Test | AC-031, AC-032 | PAGE-009 | SPEC-E04 | TASK-E04-001, TASK-E04-002, TASK-E04-004, TASK-E04-005 |
| FR-017 | FR | LiveKit Room Integration & HopRo Dark Meeting UI | AC-033, AC-034 | PAGE-010, PAGE-011, PAGE-012 | SPEC-E04 | TASK-E04-001, TASK-E04-002, TASK-E04-004, TASK-E04-005 |
| FR-018 | FR | In-Room Audio Deduplication & Remote Playback Rule | AC-035, AC-036 | PAGE-010, PAGE-011 | SPEC-E04 | TASK-E04-001, TASK-E04-003, TASK-E04-004, TASK-E04-005 |
| FR-019 | FR | Secretary Live Console & Recording Lifecycle | AC-037, AC-038 | PAGE-017 | SPEC-E04 | TASK-E04-001, TASK-E04-002, TASK-E04-004, TASK-E04-005 |
| FR-020 | FR | Live Conclusion Marking & Uncertain-Only Filter | AC-039, AC-040 | PAGE-017 | SPEC-E04 | TASK-E04-001, TASK-E04-002, TASK-E04-004, TASK-E04-005 |
| FR-021 | FR | Waiting-for-Start, Late-Join & Offline/Disconnect Recovery | AC-041, AC-042 | PAGE-009, PAGE-010, PAGE-017 | SPEC-E04 | TASK-E04-001, TASK-E04-002, TASK-E04-004, TASK-E04-005 |
| FR-022 | FR | Pluggable ASR/VAD Adapter & 8-Best Hypothesis Pipeline | AC-043, AC-044 | PAGE-010, PAGE-011, PAGE-017 | SPEC-E05 | TASK-E05-001, TASK-E05-002, TASK-E05-003, TASK-E05-005 |
| FR-023 | FR | 13-Group Phonetic Correction Engine | AC-045, AC-046 | PAGE-010, PAGE-011, PAGE-017 | SPEC-E05 | TASK-E05-001, TASK-E05-002, TASK-E05-003, TASK-E05-005 |
| FR-024 | FR | Five Post-ASR Detectors & Span Merging | AC-047, AC-048 | PAGE-010, PAGE-011, PAGE-017 | SPEC-E05 | TASK-E05-001, TASK-E05-002, TASK-E05-003, TASK-E05-005 |
| FR-025 | FR | Real-Time WebSocket Transcript & Marked-Word Push | AC-049, AC-050 | PAGE-010, PAGE-011, PAGE-017 | SPEC-E05 | TASK-E05-001, TASK-E05-003, TASK-E05-004, TASK-E05-005 |
| FR-026 | FR | Interactive Word Provenance Popover & Transcript Search | AC-051, AC-052 | PAGE-010, PAGE-011, PAGE-017 | SPEC-E05 | TASK-E05-001, TASK-E05-004, TASK-E05-005 |
| FR-027 | FR | Deterministic Number/Date/Unit Normalization (`luật số`) | AC-053, AC-054 | PAGE-018, PAGE-028 | SPEC-E06 | TASK-E06-001, TASK-E06-002, TASK-E06-005 |
| FR-028 | FR | Pluggable Constrained LLM Review Adapter & `LLM đoán` Guardrail | AC-055, AC-056 | PAGE-018, PAGE-028 | SPEC-E06 | TASK-E06-001, TASK-E06-002, TASK-E06-005 |
| FR-029 | FR | Participant Pending-Word Queue — Max 10 & 24h TTL | AC-057, AC-058 | PAGE-019 | SPEC-E06 | TASK-E06-001, TASK-E06-003, TASK-E06-004, TASK-E06-005 |
| FR-030 | FR | Word Resolution Propagation | AC-059, AC-060 | PAGE-019 | SPEC-E06 | TASK-E06-001, TASK-E06-003, TASK-E06-004, TASK-E06-005 |
| FR-031 | FR | Post-Meeting Pipeline Orchestration & Error Recovery | AC-061, AC-062 | PAGE-018 | SPEC-E06 | TASK-E06-001, TASK-E06-003, TASK-E06-004, TASK-E06-005 |
| FR-032 | FR | Draft Minutes Generation, Watermark & Conclusion Linking | AC-063, AC-064 | PAGE-020 | SPEC-E07 | TASK-E07-001, TASK-E07-002, TASK-E07-003, TASK-E07-005 |
| FR-033 | FR | Automated Minutes Cross-Check & Red Mismatch Highlight | AC-065, AC-066 | PAGE-020 | SPEC-E07 | TASK-E07-001, TASK-E07-002, TASK-E07-003, TASK-E07-005 |
| FR-034 | FR | Secretary Minutes Review Desk, `LLM đoán` Approval & Inline Edit | AC-067, AC-068 | PAGE-020, PAGE-028 | SPEC-E07 | TASK-E07-001, TASK-E07-003, TASK-E07-004, TASK-E07-005 |
| FR-035 | FR | Chair Responsive Signing Queue & Return-with-Reason | AC-069, AC-070 | PAGE-021, PAGE-030 | SPEC-E07 | TASK-E07-001, TASK-E07-003, TASK-E07-004, TASK-E07-005 |
| FR-036 | FR | Word `.docx` & PDF Export + Post-Audio-Deletion State | AC-071, AC-072 | PAGE-020, PAGE-021, PAGE-030 | SPEC-E07 | TASK-E07-001, TASK-E07-003, TASK-E07-004, TASK-E07-005 |
| FR-037 | FR | BSR Terminology Dictionary CRUD, Excel Import & Undo | AC-073, AC-074 | PAGE-023 | SPEC-E08 | TASK-E08-001, TASK-E08-003, TASK-E08-004, TASK-E08-005 |
| FR-038 | FR | Admin Self-Learning Pending-Readings Queue (`cach_doc_hoc_duoc`) | AC-075, AC-076 | PAGE-029 | SPEC-E08 | TASK-E08-001, TASK-E08-003, TASK-E08-004, TASK-E08-005 |
| FR-039 | FR | Admin Measurement Units Management | AC-077, AC-078 | PAGE-023 | SPEC-E08 | TASK-E08-001, TASK-E08-003, TASK-E08-004, TASK-E08-005 |
| FR-040 | FR | Word Minutes `.docx` Template Upload & Validation | AC-079, AC-080 | PAGE-025 | SPEC-E08 | TASK-E08-001, TASK-E08-003, TASK-E08-004, TASK-E08-005 |
| FR-041 | FR | Audio Retention Policy & Hourly Encrypted Deletion Job | AC-081, AC-082 | PAGE-026 | SPEC-E08 | TASK-E08-001, TASK-E08-003, TASK-E08-004, TASK-E08-005 |
| FR-042 | FR | HopRo Panda CSS Design System & Vietnamese `vi` Locale | AC-083, AC-084 | PAGE-003, PAGE-022, PAGE-027 | SPEC-E08 | TASK-E08-001, TASK-E08-002, TASK-E08-005 |

---

## 2. Business Rules Coverage (`BR-001` – `BR-024`)

| BR Range | Summary | Primary Specs | Enforcing Tasks |
|---|---|---|---|
| BR-001 | Non-destructive `suitenumerique/meet` preservation | SPEC-E01, SPEC-E04, SPEC-E08 | TASK-E01-002, TASK-E01-005, TASK-E04-002, TASK-E08-005 |
| BR-002, BR-003, BR-004 | Dual auth, 5-attempt 15m lockout, forced first-login password change | SPEC-E01 | TASK-E01-002, TASK-E01-004, TASK-E01-005 |
| BR-005 | 4-Role least-privilege RBAC & Admin content isolation | SPEC-E01, SPEC-E03, SPEC-E04, SPEC-E07, SPEC-E08 | TASK-E01-003, TASK-E03-002, TASK-E04-002, TASK-E07-003, TASK-E08-003 |
| BR-006, BR-007 | Separate un-prechecked consents & mandatory recording consent gate | SPEC-E02, SPEC-E04 | TASK-E02-002, TASK-E02-004, TASK-E04-002, TASK-E04-004 |
| BR-008, BR-009, BR-010 | 13 Quảng Ngãi groups, adaptive 2-round Bayesian enrollment & immediate deletion | SPEC-E02, SPEC-E05 | TASK-E02-002, TASK-E02-003, TASK-E02-004, TASK-E05-002 |
| BR-011 | Phonetic correction `Δ` formula, 0.2/0.6 thresholds & guardrails | SPEC-E05 | TASK-E05-002, TASK-E05-003, TASK-E05-005 |
| BR-012 | In-room ±300ms deduplication, `nói chồng` & anti-feedback remote playback | SPEC-E04 | TASK-E04-003, TASK-E04-004, TASK-E04-005 |
| BR-013 | Join-time personalized terminology expansion (`p >= 0.6` in-memory) | SPEC-E03, SPEC-E08 | TASK-E03-003, TASK-E03-005, TASK-E08-003 |
| BR-014 | Five post-ASR detectors (D1–D5) & span merging | SPEC-E05 | TASK-E05-002, TASK-E05-003, TASK-E05-005 |
| BR-015 | Deterministic `luật số` post-meeting only (live stays raw) | SPEC-E05, SPEC-E06 | TASK-E05-003, TASK-E06-002, TASK-E06-005 |
| BR-016, BR-017 | Constrained LLM review, `LLM đoán` approval gate & anti-self-training guardrail | SPEC-E06, SPEC-E07 | TASK-E06-002, TASK-E06-003, TASK-E07-003, TASK-E07-004 |
| BR-018, BR-019 | Participant max-10/24h pending-word cap & text-only `cach_doc_hoc_duoc` queue | SPEC-E06, SPEC-E08 | TASK-E06-003, TASK-E06-004, TASK-E08-003, TASK-E08-004 |
| BR-020, BR-021 | Minutes conclusion traceability, cross-check mismatch & Luật 134/2025 watermark | SPEC-E07 | TASK-E07-002, TASK-E07-003, TASK-E07-004, TASK-E07-005 |
| BR-022 | Scheduled encrypted audio deletion independent of signing + content-free logs | SPEC-E07, SPEC-E08 | TASK-E07-003, TASK-E08-003, TASK-E08-005 |
| BR-023 | Pluggable AI/LLM mock-mode adapter contract (`HOPRO_AI_MODE=mock|live`) | SPEC-E02, SPEC-E03, SPEC-E05, SPEC-E06, SPEC-E07 | TASK-E02-003, TASK-E03-003, TASK-E05-002, TASK-E06-002, TASK-E07-002 |
| BR-024 | Canonical `hopro.css` tokens in `panda.config.ts` (ban `#4e61f6`) | SPEC-E01, SPEC-E04, SPEC-E08 | TASK-E08-002, TASK-E08-005 |

---

## 3. Non-Functional Requirements Coverage (`NFR-001` – `NFR-016`)

| NFR ID | Category | Primary Verification Specs & Gate C Tasks |
|---|---|---|
| NFR-001, NFR-002, NFR-003 | Performance (Live ≤5s, Post-meeting ≤5m, API ≤300ms) | SPEC-E05 (`TASK-E05-005`), SPEC-E06 (`TASK-E06-005`), SPEC-E02 (`TASK-E02-005`) |
| NFR-004 | Scalability & Storage (20 speakers, ≤144 MB/hr/10 speakers) | SPEC-E04 (`TASK-E04-005`), SPEC-E08 (`TASK-E08-005`) |
| NFR-005 | Offline / Air-Gapped On-Premises Operation (local fonts, zero CDN) | SPEC-E08 (`TASK-E08-002`, `TASK-E08-005`) |
| NFR-006, NFR-007, NFR-008 | Security (Auth, Encryption at Rest, Content-Free Logs) | SPEC-E01 (`TASK-E01-005`), SPEC-E08 (`TASK-E08-003`, `TASK-E08-005`) |
| NFR-009 | Legal Compliance (Luật 91/2025, NĐ 356/2025, Luật 134/2025) | SPEC-E02 (`TASK-E02-005`), SPEC-E04 (`TASK-E04-005`), SPEC-E07 (`TASK-E07-005`) |
| NFR-010, NFR-012 | Accessibility (WCAG AA, 48px targets, font scale) & Responsive (`390px`/`1440px`) | SPEC-E08 (`TASK-E08-002`, `TASK-E08-005`), SPEC-E01..E07 FE tasks |
| NFR-011 | Zero Regression on `suitenumerique/meet` v1.42.0 (`make test`) | SPEC-E01 (`TASK-E01-005`), SPEC-E08 (`TASK-E08-005`) |
| NFR-013 | Reliability & Optimistic Locking (`version`) + Idempotent Deletion Retry | SPEC-E07 (`TASK-E07-003`, `TASK-E07-005`), SPEC-E08 (`TASK-E08-003`, `TASK-E08-005`) |
| NFR-014, NFR-015 | AI Accuracy Targets & Pluggable Adapter Maintainability | SPEC-E04 (`TASK-E04-005`), SPEC-E05 (`TASK-E05-005`), SPEC-E06 (`TASK-E06-005`) |
| NFR-016 | Observability & Structured Content-Free Audit Events | SPEC-E01, SPEC-E02, SPEC-E07, SPEC-E08 (`TASK-E08-005`) |

---

## 4. Page Coverage Summary (`PAGE-001` – `PAGE-030`)

All 30 pages (`158` artboards + `3` new gap views) are mapped to Epics and implementation tasks:
- **E01 (`TASK-E01-004`):** `PAGE-001`, `PAGE-002`, `PAGE-003`, `PAGE-024`
- **E02 (`TASK-E02-004`):** `PAGE-004`, `PAGE-005`, `PAGE-006`, `PAGE-007`
- **E03 (`TASK-E03-004`):** `PAGE-008`, `PAGE-013`, `PAGE-014`, `PAGE-015`, `PAGE-016`
- **E04 (`TASK-E04-004`):** `PAGE-009`, `PAGE-010`, `PAGE-011`, `PAGE-012`, `PAGE-017`
- **E05 (`TASK-E05-004`):** embedded live provenance & search in `PAGE-010`, `PAGE-011`, `PAGE-017`
- **E06 (`TASK-E06-004`):** `PAGE-018`, `PAGE-019`
- **E07 (`TASK-E07-004`):** `PAGE-020`, `PAGE-021`, `PAGE-028`, `PAGE-030`
- **E08 (`TASK-E08-002`, `TASK-E08-004`):** `PAGE-022`, `PAGE-023`, `PAGE-025`, `PAGE-026`, `PAGE-027`, `PAGE-029`
