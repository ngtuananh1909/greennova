# Product Requirements Document (PRD) — HopRo (BSR05)

## Document Metadata

| Field | Value |
|---|---|
| **Product Name** | **HopRo** (`HọpRõ`) — Internal Meeting Speech-to-Text & Minutes Platform |
| **Project Slug** | `hopro-bsr05` |
| **Competition / Problem** | GREENOVA Challenge 2027 — Track B (Working Prototype), Problem **BSR05** |
| **Version** | 1.0 (Baseline Locked after Gate 1) |
| **Date** | 2026-12-29 |
| **Repository** | Monorepo `greennova` (extending `suitenumerique/meet` v1.42.0) |
| **Core Team** | `huy` (Tech Lead), `billy` (Fullstack), `fyxh` (Fullstack), `hoang` (AI Engineer) |
| **Key Checkpoint** | **Go/No-Go Gate: 2027-01-31** (Track B vs. Track A pivot); **Final Submission: 2027-03-01 23:59 (+07)** |

---

## 1. Problem Statement & Vision

### 1.1 Business Context
At Binh Son Refining and Petrochemical Joint Stock Company (BSR), technical and operational meetings routinely bring together engineers, operators, and managers from Northern, Central, and Southern Vietnam, with a high concentration of **Quảng Ngãi local dialect** speakers. Currently, meeting secretaries manually take notes and consolidate formal meeting minutes (*biên bản cuộc họp*) after sessions. This process is slow, error-prone, and misses critical technical details—particularly when speakers combine regional phonetic mergers (13 documented Quảng Ngãi vowel, coda, tone, and consonant mergers), refinery terminology (e.g., `RFCC`, `CDU`, `PCCC`, `LPG`), English technical terms (`shutdown`, `turnaround`), and numerical specifications.

### 1.2 Product Vision
**HopRo** is an on-premises, internet-independent web meeting and transcription platform built by extending the open-source `suitenumerique/meet` (v1.42.0) video-conferencing stack. HopRo captures isolated per-speaker audio streams, adapts to each speaker's individual phonetic merger profile via a 3-minute voice enrollment, highlights uncertain spans and domain terminology in real time, runs a deterministic numerical normalizer and constrained post-meeting LLM review, and guides secretaries and chairs through auditable, audio-backed meeting minutes approval, digital sign-off, and `.docx`/`.pdf` export—while strictly honoring Vietnamese personal data protection law and scheduled encrypted audio deletion.

---

## 2. Goals & Non-Goals

### 2.1 Product Goals (In Scope for MVP)
1. **Preserve Existing Platform Integrity:** Retain 100% of existing `suitenumerique/meet` v1.42.0 backend capabilities (OIDC, LiveKit SFU, rooms, recordings, webhooks, summary service, RBAC, E2EE) intact while adding HopRo capabilities additively.
2. **Dual Authentication & Enterprise Account Governance:** Support both existing Keycloak OIDC and Employee ID (`Mã nhân viên`) + password login with brute-force lockout, forced first-login password change, and Admin account lifecycle management.
3. **Personalized Dialect Adaptation:** Enable every participant to complete a consent-gated, 13-to-39 sentence voice enrollment that builds a transparent, user-deletable 13-group phonetic probability profile.
4. **In-Room & Hybrid Meeting Transcription:** Support multi-device in-room meetings (with ±300ms audio deduplication and anti-feedback controls), online meetings, and hybrid meetings with live speaker-attributed transcripts, interactive word provenance popovers, and Secretary conclusion marking.
5. **Pluggable AI/LLM Pipeline (Mock-Ready MVP):** Deliver complete end-to-end backend, agent, summary, and frontend workflows using clean pluggable adapters in **mock mode** for unbuilt AI endpoints (Gipformer 1.5 / `sherpa-onnx` ASR, phonetic scorer, 5 detectors, `Qwen3.5-4B` constrained review & drafting) so the AI Engineer (`hoang`) can hot-swap live inference services via configuration without refactoring BE or FE.
6. **Auditable Minutes Governance & Self-Learning Glossary:** Enforce deterministic number/date/unit normalization (`luật số`), mandatory Secretary approval for **`LLM đoán`** proposals, red cross-check mismatch highlighting, conclusion-to-audio traceability, Chair sign-off/return, `.docx`/`.pdf` export, and an Admin-approved self-learning reading queue (`cach_doc_hoc_duoc`).
7. **Privacy-by-Design & On-Premises Operation:** Run completely offline on BSR's internal network, collect 3 separate un-prechecked consents with immutable audit evidence, exclude meeting content from system logs, and automatically delete encrypted raw audio on schedule regardless of signing status.

### 2.2 Explicit Non-Goals (Out of Scope for MVP)
- **Immediate BSR Production Deployment:** Per BSR05 PDF (p. 3), live deployment onto BSR's production IT infrastructure is explicitly not required for the competition.
- **Training ASR on Merged Dialect Audio:** The system intentionally does *not* fine-tune ASR to map merged pronunciations directly to standard words (which would corrupt Northern/Southern speakers); dialect correction stays strictly in the per-speaker phonetic scorer.
- **Automated AI Self-Training Loops:** LLM selections and guesses **never** update speaker voice profiles or the learned-reading queue without explicit human confirmation.
- **Third-Party Cloud AI APIs in Production Mode:** No audio or transcript data may leave the on-premises server boundary.
- **Cryptographic Hardware CA / USB-Token Digital Signatures:** MVP Chair sign-off records authenticated electronic approval with timestamp, user ID, and version hash; PKI/USB-token integration is deferred post-competition.

---

## 3. Target Users & Personas

| Role (EN / VI) | Primary Context & Device | Core Jobs-to-be-Done |
|---|---|---|
| **Participant** (`Người dự`) | Engineers, operators, staff joining in-room (mobile/laptop) or remotely. Mobile-first responsive. | Enroll voice profile once (~3 min), give explicit recording consent, follow live transcript & conclusions, confirm up to 10 uncertain words post-meeting, view/delete own voice profile. |
| **Secretary** (`Thư ký`) | Administrative/technical staff running meetings and preparing official minutes. Desktop-first responsive. | Create/cancel meetings, upload agenda docs & verify extracted terms, control recording (start/pause/end), mark conclusions with assignees/due dates, review uncertain/mismatched/`LLM đoán` spans, approve draft minutes, send for signing, export `.docx`/`.pdf`. |
| **Chair** (`Chủ trì`) | Department heads, plant managers leading meetings and authorizing minutes. Responsive mobile + desktop. | Create meetings (shared with Secretary), review 3-point conclusion summary or full serif `.doc` minutes, play source audio for any conclusion, sign or return minutes with mandatory reason. |
| **Admin** (`Quản trị`) | IT / Knowledge Management administrator. Desktop-first responsive. | Manage user accounts (create, temp password, lock/unlock), curate BSR terminology dictionary & Excel imports, approve/reject learned readings (`cach_doc_hoc_duoc`), manage measurement units, upload/validate Word `.docx` templates, configure global audio retention policy (3/7/14 days). **Zero automatic read access to meeting transcripts or minutes.** |

---

## 4. 4-Role RBAC Matrix (Least-Privilege Governance)

Legend: `C` Create, `R` Read, `U` Update, `D` Delete, `X` Execute/Action, `Own` Self/Assigned meetings only, `—` Denied (`403 Forbidden`).

| Capability / Resource | Participant (`Người dự`) | Secretary (`Thư ký`) | Chair (`Chủ trì`) | Admin (`Quản trị`) |
|---|---|---|---|---|
| Login (OIDC / Employee ID + Password) & Own Font Scale | X | X | X | X |
| Own Voice Consent, Enrollment & Voice Profile (`R/U/D`) | Own | Own | Own | Own |
| Meeting Creation, Edit, Cancel, Document Upload | — | C/R/U/D (Own) | C/R/U/D (Own) | — |
| Per-Meeting Terminology List Edit | — | R/U (Own) | R/U (Own) | — |
| Meeting Lobby Consent & Join Room | X (Invited) | X (Own) | X (Own) | — (unless invited) |
| Live Recording Controls (Start/Pause/Resume/End) | — | X (Own) | — | — |
| Live Transcript View & Word Provenance Popover | R (Own) | R (Own) | R (Own) | — |
| Mark / Edit Live Conclusions | — | C/U/D (Own) | R (Own) | — |
| Post-Meeting Own Pending Words (≤10, 24h) | R/X (Own) | R/X (Own) | R/X (Own) | — |
| Draft Minutes Review, Inline Edit, `LLM đoán` Approval | — | R/U/X (Own) | R (Own) | — |
| Send Minutes for Signing | — | X (Own) | — | — |
| Sign or Return Minutes (with reason) | — | — | X (Own) | — |
| Export Approved/Signed Minutes (`.docx` / `.pdf`) | — | X (Own) | X (Own) | — |
| BSR Terminology Dictionary CRUD & Excel Import | — | R (for lookup) | R (for lookup) | C/R/U/D |
| Learned Readings Queue (`cach_doc_hoc_duoc`) Approve/Reject | — | — | — | R/X |
| Measurement Units List CRUD | — | R | R | C/R/U/D |
| User Account CRUD, Temp Password, Lock/Unlock | — | — | — | C/R/U/X |
| Word Minutes `.docx` Template Upload & Validation | — | R | R | C/R/D |
| Global Audio Retention Policy (3/7/14d + override toggle) | — | R | R | R/U |
| Audio Deletion Audit Log (metadata only, no content) | — | — | — | R |

> **Strict Isolation Rule:** An `Admin` user **never** gains implicit read access to meeting transcripts, audio recordings, pending words, or meeting minutes. If an Admin must attend a meeting as a participant, they are invited explicitly to `nguoi_tham_du` and receive only `Participant`-level access for that specific meeting.

---

## 5. Core User Journeys

| ID | Journey Name | Actor(s) | End-to-End Flow Summary |
|---|---|---|---|
| **UJ-01** | First-Time Login & Accessibility Setup | All Roles | User signs in via Employee ID + temporary password (or OIDC) → forced password change (≥8 chars, lowercase, ≥1 digit) → routed to role home (`B1`/`E1`/`F22`/`G1`) → optionally selects font scale (`1.0× / 1.2× / 1.35×`). |
| **UJ-02** | Consent-Gated Voice Enrollment & Profile Control | Participant (any role) | User reviews 2 un-prechecked voice consents (profile storage + optional model improvement) → grants mic permission → reads 13 Round 1 sentences (target words hidden) → optionally completes adaptive Round 2 (2 sentences per merged group, max 39 total) → inspects 13-group probability profile → may re-enroll or permanently delete profile at any time. |
| **UJ-03** | Meeting Creation & Document Term Extraction | Secretary / Chair | User opens 3-step wizard → Step 1: enters title, date/time, mode (`in_room`/`online`/`hybrid`), retention override (if enabled) → Step 2: selects Chair, Secretary, Participants → Step 3: uploads `.docx`/`.xlsx`/`.pdf` (≤20MB), reviews auto-extracted BSR terms/acronyms, adds/removes terms → sends invites. |
| **UJ-04** | Lobby Consent Gate & Live In-Room Meeting | Participant, Secretary, Chair | Invited user enters lobby → checks un-prechecked recording consent (unconsented users are blocked from mic/recording) → passes 5-second mic test → joins LiveKit room; server expands speaker-specific terminology readings → Secretary starts recording → live transcript streams with `.doi`/`.nghi` highlights → Secretary marks conclusions with assignee/due date → Secretary pauses/ends recording. |
| **UJ-05** | Post-Meeting AI Pipeline & Participant Word Confirmation | System, Participant | On recording end, server runs (1) deterministic `luật số`, (2) constrained LLM review on marked/uncertain spans, (3) draft minutes + red cross-check, (4) dispatches ≤10 remaining uncertain sentences per speaker (24h TTL) → Participant plays audio snippet, picks candidate or enters custom text → system updates transcript, minutes, speaker voice profile, and `cach_doc_hoc_duoc` queue. |
| **UJ-06** | Secretary Minutes Review & `LLM đoán` Approval | Secretary | Secretary opens draft minutes (watermarked `"bản gỡ tự động, chưa kiểm tra"`) → navigates marked spots (uncertain, red cross-check mismatches, unapproved `LLM đoán`) → plays source audio, inspects provenance (`máy / luật số / LLM / người nói`), edits inline, explicitly approves/rejects `LLM đoán` → marks reviewed → sends to Chair for signing. |
| **UJ-07** | Chair Review, Sign-Off / Return & Export | Chair, Secretary | Chair opens pending queue (mobile or desktop) → reads 3-conclusion summary or full serif `.doc` minutes → plays source audio linked to conclusions → signs (or returns with mandatory reason to Secretary) → Secretary/Chair exports formatted `.docx` (using Admin template) or `.pdf`. |
| **UJ-08** | Admin Knowledge, Account & Retention Governance | Admin | Admin creates/locks accounts, imports BSR glossary via Excel, reviews hit-counted `cach_doc_hoc_duoc` learned readings (approve → variant; reject → delete), validates uploaded `.docx` templates, configures 3/7/14-day retention, and verifies hourly encrypted-audio deletion audit logs. |

---

## 6. Success Metrics, KPIs & Go/No-Go Checkpoint

### 6.1 Product & Technical KPIs
| KPI | Target | Current Baseline (2026-12-29) | Measurement Method |
|---|---|---|---|
| **Live Transcript Latency** | ≤ 5 seconds after speech segment end | Unmeasured (Mock MVP) | End-to-end timestamp delta (VAD end → WS render) |
| **Post-Meeting Processing Time** | ≤ 5 minutes for a 60-minute meeting | Unmeasured (Mock MVP) | Job completion delta (`recording_end` → draft ready) |
| **In-Room Speaker Attribution** | ≥ 95% accuracy (4 devices, 15 min) | Unmeasured | Manual audit of 4-device in-room test |
| **Phonetic False Replacement Rate** | ≤ 1.0% on real multi-regional audio | 0.46% clean text / 1.09% @15% ASR noise (simulation only) | Real-voice benchmark across Bắc/Trung/Nam + Quảng Ngãi |
| **Dialect Accuracy Regression Guard** | ≤ 0.5 WER/CER point degradation on Bắc/Trung/Nam if fine-tuned | N/A | Multi-regional holdout test set |
| **Audio Deletion Compliance** | 100% of expired audio files deleted within 1 hour of deadline | N/A | Hourly Celery beat job + immutable deletion audit log |
| **Existing Meet Regression Rate** | 0 broken existing `suitenumerique/meet` tests/endpoints | Baseline green | Automated `make test` suite (backend + summary + frontend) |

### 6.2 Mandatory Competition Go/No-Go Gate — 2027-01-31
Per `docs/...md:384`, the team evaluates Track B readiness on **2027-01-31**:
- **GO (Remain in Track B — Working Prototype):**
  1. At least **3 devices** successfully conduct an in-room meeting end-to-end without acoustic feedback or duplicate sentences and produce downloadable Word/PDF minutes.
  2. Real-voice accuracy benchmark completed on **≥ 10 Quảng Ngãi speakers** (plus Bắc/Trung/Nam comparison).
- **NO-GO (Pivot to Track A — Architecture & Methodology Proposal):**
  - If either criterion fails by 2027-01-31, freeze prototype scope and package architecture, data methodology, simulation evidence, and evaluation plan for Track A before **2027-03-01 23:59 (+07)**.

---

## 7. Legal, Compliance & Risk Register

### 7.1 Vietnamese Legal & Regulatory Alignment
> *Note: Legal mapping below reflects engineering design assumptions and requires formal legal counsel review before any BSR pilot.*

1. **Law No. 91/2025/QH15 on Personal Data Protection:**
   - **Article 9 (Explicit Consent):** 3 separate, un-prechecked consent checkboxes (voice profile storage, optional model improvement, per-meeting recording). Never bundled or pre-selected.
   - **Article 10 (Withdrawal of Consent):** Users can withdraw voice profile consent at any time (`DELETE /api/v1.0/hopro/me/voice-profile`).
   - **Article 14 (Data Deletion):** Immediate deletion of `ho_so_giong` on withdrawal; scheduled hourly deletion of encrypted `am_thanh` files regardless of minutes signing status.
   - **Article 25 (Employee Workplace Notice):** Clear pre-enrollment and pre-meeting disclosure explaining what is recorded, purpose, retention period, and deletion rights.
2. **Decree No. 356/2025/NĐ-CP:**
   - Immutable consent evidence log (`dong_y`) capturing user ID, purpose, exact consent copy version, grant timestamp, IP/session metadata, and withdrawal timestamp.
3. **Law No. 134/2025/QH15 on Artificial Intelligence:**
   - Mandatory AI transparency watermark (`"bản gỡ tự động, chưa kiểm tra"`) on all unapproved transcripts and draft minutes, plus explicit visual provenance for AI-altered words (`đã đổi`, `còn nghi`, `LLM đoán`).
4. **BSR05 Competition Confidentiality (PDF p. 3):**
   - BSR provides zero data; team uses lawful public/consented speech data only; zero disclosure of any BSR internal information to third parties.

### 7.2 Risk Register & Mitigations

| Risk ID | Risk Description | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| **RSK-01** | `sherpa-onnx` hotword biasing incompatible with Gipformer 1.5 ONNX. | High | Medium | Fallback to 8-best hypothesis rescoring in phonetic scorer (`docs/...md:610`); isolate behind pluggable ASR adapter. |
| **RSK-02** | Real-voice false replacement rate exceeds 1% under noisy ASR. | High | Medium | Retune `Δ` threshold, `λ`, and LM mixing `α` on real ViMD/collected Quảng Ngãi audio; keep `0.2 ≤ p < 0.6` as uncertain-only. |
| **RSK-03** | BSR meeting rooms restrict personal mobile phones. | Medium | Medium | Build full responsive desktop + mobile support for all participant, lobby, meeting, and Chair flows (laptop + USB mic fallback). |
| **RSK-04** | Local GPU OOM or `Qwen3.5-4B` malformed JSON / hallucination. | High | Medium | Send only marked spans ±2 sentences (not full transcript); strict JSON schema validator rejects out-of-list selections; fallback keeps original word + flags `còn nghi`. |
| **RSK-05** | iOS/Android browser screen-lock suspends WebRTC microphone capture. | Medium | High | Display Screen Wake Lock / keep-screen-on guidance in mobile meeting UI + immediate disconnect/no-audio alert to both user and Secretary (`D9`, `E27`). |
| **RSK-06** | Unverified dataset licenses (VNTC, LSVSC, ViMD) or Group 12 (`v→d`) citation gap. | Medium | Medium | Audit dataset licenses before training; document Group 12 empirically during 10-speaker Quảng Ngãi data collection. |
| **RSK-07** | Refactoring breaks existing `suitenumerique/meet` v1.42.0 features. | High | Low | Strictly additive backend namespace/models, preserve OIDC/LiveKit/recording/E2EE, run full `make test` regression suite on every PR. |
