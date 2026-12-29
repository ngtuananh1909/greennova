# BA & Architecture Ingest Report — HopRo (BSR05)

- **Project:** HopRo (`hopro-bsr05`) — Internal Meeting Speech-to-Text & Minutes Application (BSR05 / GREENOVA Challenge 2027)
- **Document Version:** 1.0 (Stage A — Foundational Ingest)
- **Date:** 2026-12-29
- **Source Root (Immutable):** `docs/Tài liệu/`
- **Target Docs Root:** `docs/ba/`
- **Repository Baseline:** `greennova` (`suitenumerique/meet` v1.42.0 fork, branch `main`, HEAD `b8e651fd`)
- **Language:** 100% Technical English (Vietnamese retained solely for literal UI copy, statutory act titles, and phonetic examples)

---

## 1. Executive Summary

This report consolidates the complete read-only ingestion of:
1. The official competition problem statement (`BSR05 · ... · GREENOVA Challenge 2027.pdf`, 5 pages).
2. The team's solution dossier and technical design (`Hồ sơ giải pháp BSR05 – Bản Quảng Ngãi, 13 nhóm âm, thuật ngữ và tiếng Anh.md`, v0.4, 898 lines, plus 3 architecture/workflow/timeline PNG diagrams).
3. The complete UI design system and screen export (`design/hopro.css`, `design/README.md`, `design/canvas.json`, and all **158** `*.dc.html` artboards across 9 canvas pages).
4. The existing `greennova` monorepo (`src/backend`, `src/frontend`, `src/agents`, `src/summary`, `compose.yml`).
5. All **6 confirmed Gate 1 decisions** from the stakeholder `/grill-me` alignment session.

No files in `docs/Tài liệu/` were modified, renamed, or deleted. All 10 cross-document contradictions and 10 BA gaps identified during ingestion have been resolved via Gate 1 decisions or explicitly tracked as open verification items.

---

## 2. Complete Source Inventory

| # | Relative Path (under `docs/Tài liệu/`) | Type | Size / Scope | Ingestion Status & Key Findings |
|---|---|---|---|---|
| 1 | `BSR05 · Xây dựng giải pháp ứng dụng AI nhận dạng giọng nói và chuyển đổi thành văn bản trong cuộc họp · GREENOVA Challenge 2027.pdf` | PDF (5 pp.) | 1.66 MB | Extracted via `pdftotext -layout` + 150 DPI PNG visual check (recovered p.1 hero title missed by text layer). Defines BSR05 problem, Bắc/Trung/Nam + Quảng Ngãi dialect focus, Track A/B deliverables, 50M VND prize, zero BSR-provided data, and privacy/non-disclosure constraints. |
| 2 | `docs/Hồ sơ giải pháp BSR05 – Bản Quảng Ngãi, 13 nhóm âm, thuật ngữ và tiếng Anh.md` | Markdown | 81.1 KB / 898 lines | Read in full (L1–L898). Design v0.4 (2026-12-22, `@Huy`). Specifies 13 Quảng Ngãi phonetic merger groups, Bayesian voice profile formula, Δ correction scoring, in-room deduplication, 5 post-ASR detectors, deterministic number/date/unit normalization, constrained `Qwen3.5-4B` review, self-learning glossary queue, 14 DB tables, 20 APIs, 13 acceptance checks, 39+20+10 enrollment/test sentences, legal basis, and 31/01/2027 Go/No-Go gate. |
| 3 | `docs/Hồ sơ giải pháp BSR05 – Bản Quảng Ngãi, 13 nhóm âm, thuật ngữ và tiếng Anh.zip` | ZIP Archive | 460.9 KB / 4 entries | Listed only (not extracted). Mirrors `.md` + 3 `images/chart-*.png` files. |
| 4 | `docs/images/chart-09f80a18aa60f824.png` | PNG Diagram | 142.8 KB | 7-stage, 4-role operational workflow (`docs/...md:111`). |
| 5 | `docs/images/chart-97f5b03d4293295f.png` | PNG Diagram | 88.7 KB | On-premises system architecture diagram (`docs/...md:293`). |
| 6 | `docs/images/chart-3356ecaac5b9dbde.png` | PNG Chart | 110.6 KB | Project timeline 2026-12-22 to 2027-03-01 (`docs/...md:354`). |
| 7 | `design/README.md` | Markdown | 8.9 KB / 207 lines | Complete catalog of 158 `*.dc.html` artboards across 9 groups (`Z`, `A/Main`, `B`, `C`, `D`, `E`, `F`, `G`, `H`). |
| 8 | `design/hopro.css` | CSS Design System | 17.8 KB / 106 lines | **Canonical** design tokens: BSR green `#1f7a3f`, `'Be Vietnam Pro'` UI font, `'Times New Roman', Tinos, serif` for `.doc` minutes, 48px controls, 3px blue focus ring, dual-channel `.wd` highlights, dark `#16181d` meeting surface. |
| 9 | `design/ds/itzone/tokens.json` | JSON Tokens | 20.7 KB | **Deprecated/Leftover** IT-Zone theme (`iz-primary: #4e61f6` blue). Explicitly banned per Gate 1 Decision #5. |
| 10 | `design/canvas.json` | JSON Canvas | 78.4 KB | 9 pages, 158 artboards (59 mobile `390×844`, 99 desktop `1440×900` / `1960×N`), 165 interaction & transition annotations. |
| 11 | `design/*.dc.html` (158 files) | React/HTML Artboards | ~2.1 MB total | All 158 artboards inventoried and mapped to `PAGE-001..PAGE-030` in `docs/ba/MODULES_AND_PAGES.md`. |
| 12 | `design/_runtime/` | JS Runtime | 233 KB / 3 files | Artboard viewer runtime (`react.js`, `react-dom.js`, `support.js`); not part of production codebase. |
| 13 | `design/Giao diện HọpRõ-project.zip` | ZIP Archive | 2.14 MB / 165 entries | Listed only (not extracted). Export archive of `design/`. |

---

## 3. Existing Codebase Baseline (`greennova` Monorepo)

Surveyed at branch `main`, commit `b8e651fd` (`suitenumerique/meet` v1.42.0):

| Layer | Path | Core Stack | Existing Capabilities to Preserve | BSR05 / HopRo Gaps to Add |
|---|---|---|---|---|
| **Backend** | `src/backend/` | Python ≥3.15, Django 6.1.4, DRF 3.18.3, Celery 5.6.3, PostgreSQL 16, Redis 5, Garage S3, `mozilla-django-oidc` 5.0.2, `livekit-api` 1.2.2 | OIDC auth, `User`/`Room`/`ResourceAccess`/`Recording`/`RecordingAccess`, LiveKit token auth & webhooks, E2EE guards, `SubtitleService`, external API, structured `core/audit/`. | Dual Employee ID + password auth & lockout; 4-role HopRo RBAC; 14+ new HopRo domain tables; 30+ HopRo REST/WS endpoints; pluggable AI/LLM mock adapters; Word/PDF export; hourly encrypted-audio deletion job. |
| **Frontend** | `src/frontend/` | React 18.3.1, TypeScript 6.0.3, Vite 8.0.14, Panda CSS 1.11.1, `react-aria-components` 1.20.0, TanStack Query 5.101.4, Valtio 2.3.2, Wouter 3.10.0, `i18next` 26.3.6, `livekit-client` 2.26.0 | Room conferencing, LiveKit subtitles bar (`Subtitles.tsx`), recording side panel, recording download page, accessibility stores, Panda CSS build pipeline. | Map `hopro.css` BSR green tokens into `panda.config.ts`; add `vi` locale; build all HopRo views (A–H + missing `LLM đoán` & `cach_doc_hoc_duoc` UIs); responsive desktop/mobile flows; font scale `1.0×/1.2×/1.35×`. |
| **LiveKit Agents** | `src/agents/` | Python ≥3.14, `livekit-agents` 1.8.9, `livekit-plugins-silero` 1.8.9, Deepgram/Kyutai/Voxtral/Nemotron adapters | `multi_user_transcriber.py` (per-participant audio tracks), `metadata_collector.py` (VAD timeline + chat → S3 JSON). | Pluggable HopRo ASR/phonetic/detector adapter (`mock` MVP → Gipformer 1.5 / `sherpa-onnx`), in-room ±300ms deduplication, real-time segment & marked-word streaming to backend. |
| **Summary Service** | `src/summary/` | Python ≥3.15, FastAPI 0.165.0, Celery 5.6.3, `openai` 3.37.0, Langfuse 4.14.1 | Async `transcribe-queue-v2` & `summarize-queue-v2`, WhisperX multipart client, VAD-overlap `user_assign.py`, LaSuite Docs push. | Add `vi` language support; pluggable deterministic `luật số` normalizer + constrained `Qwen3.5-4B` mock/real adapter; Vietnamese minutes generation & cross-check; DB persistence instead of LaSuite Docs-only push. |

---

## 4. Contradictions & Gate 1 Resolutions

| # | Contradiction / Tension Found in Raw Docs | Gate 1 Resolution (Locked) |
|---|---|---|
| 1 | **Design token conflict:** `design/hopro.css` (`#1f7a3f` BSR green, Be Vietnam Pro) vs leftover `design/ds/itzone/tokens.json` (`#4e61f6` blue). | **Resolved (Q5):** `hopro.css` is canonical; map into `src/frontend/panda.config.ts`. Explicitly ban importing `ds/itzone/tokens.json`. |
| 2 | **LLM & `luật số` missing from 158 HTML artboards:** Zero occurrences of `LLM đoán` or `luật số` in `design/*.dc.html`; `E30.dc.html` claims *"Máy chỉ chọn trong những từ đã nghe"*. | **Resolved (Q2):** Run LLM & unbuilt AI endpoints behind clean pluggable mock adapters for MVP, AND add full UI badges, provenance tags (`máy / luật số / LLM / người nói`), and mandatory Secretary `LLM đoán` approval flow (`PAGE-028`) so nothing from `docs/...md` is dropped. |
| 3 | **Admin self-learning queue (`cach_doc_hoc_duoc`) missing from `G1.dc.html`:** Backend requires `GET /terms/pending` & approve/reject, but `G1` only shows flat glossary table. | **Resolved (Q2):** Add dedicated Admin Pending Learned Readings tab/view (`PAGE-029`) inside Terminology Management (`G1–G7`). |
| 4 | **Word provenance & 4th highlight state mismatch:** `.md` defines `đã đổi` / `còn nghi` + `ai đổi`; `hopro.css` defines 4 classes (`.doi`, `.nghi`, `.lech`, `.ok`) with no separate class for `LLM đoán`. | **Resolved (Q2 + Q5):** Extend `.wd` taxonomy cleanly: `.wd.doi` (auto/rule/LLM selected), `.wd.nghi` (uncertain), `.wd.llm` (new distinct style for unapproved `LLM đoán` using violet/indigo dashed or badge+border dual channel), `.wd.lech` (red cross-check mismatch), `.wd.ok` (human confirmed), with provenance pill in popover. |
| 5 | **Meeting creation & Chair signing device split:** `.md` grants both Secretary and Chair meeting creation; artboards only show desktop creation (`E8–E20`) and mobile Chair signing (`F22–F30`). | **Resolved (Q4 + Q5):** Both Secretary and Chair can create meetings (responsive desktop + mobile), and Chair can sign/return minutes on both mobile and desktop (`PAGE-030`). |
| 6 | **Separate consent checkboxes (2 vs 3):** Luật 91/2025 Điều 9 requires 3 separate checkboxes; `B7.dc.html` has 2 (voice profile + model improvement) while recording consent is in lobby `C2/C8`. | **Resolved (Architecture):** Preserve split-by-journey (2 un-prechecked checkboxes at voice enrollment + 1 un-prechecked checkbox at meeting lobby = 3 distinct, non-bundled consents logged to `dong_y` with purpose, text version, timestamp, and withdrawal timestamp). Flag for legal counsel review before BSR pilot. |
| 7 | **Audio retention deadline (global vs per-meeting):** `.md` sets per-meeting retention; `G15.dc.html` sets global default `{3, 7, 14 days}` with optional toggle for Secretary override. | **Resolved (Q4):** Support global Admin default (`3 / 7 / 14 days`) + Admin toggle `allow_secretary_retention_override`; when enabled, Step 1 of Create Meeting (`E8`) renders retention selector defaulting to global policy. |
| 8 | **Text-only simulation vs real voice benchmarks:** 97.6% recovery / 0.46% false replacement was clean-text only; with 15% ASR noise false replacement rose to 1.09% (and 2.3% on 50 sentences). | **Resolved (PRD/NFR):** Explicitly distinguish text-only baseline from unmeasured real-voice benchmarks; gate Bảng B continuation on 31/01/2027 Go/No-Go real-voice validation (≥10 Quảng Ngãi speakers + 3-device in-room test). |
| 9 | **In-room phone ban risk at BSR:** Mobile-first attendee flows assume phones on table, but BSR may restrict phones in rooms. | **Resolved (Q5):** All core participant flows (`B`, `C`, `D`, `F1–F8`) must be fully responsive across mobile and desktop (laptop/USB mic fallback supported seamlessly). |
| 10 | **Absence of `"Quảng Ngãi"` string in UI artboards:** Marketing/proposal highlights Quảng Ngãi dialect, whereas UI uses neutral copy (*"giọng của bạn"*). | **Resolved (PRD/Design):** Keep neutral, inclusive Vietnamese copy in the application UI (*"giọng của bạn"*, *"hồ sơ giọng"*); retain *"Quảng Ngãi"* in competition dossier, PRD, and benchmark reporting. |

---

## 5. BA Gap Matrix & Closure Status

| Category | Gap Identified | Closure / Disposition in Stage A Docs |
|---|---|---|
| **Team & Governance** | Team roster & AI agents undefined in `.md`. | **Closed (Q6):** 4-member roster locked (`billy`, `fyxh`, `hoang`, `huy`), each using `["antigravity", "codex"]`. Hardware/advisor procurement tracked as PRD Risk. |
| **Auth & Security APIs** | Zero auth/account/template/retention APIs in `.md`. | **Closed:** Fully specified in `FRD.md` (`E01`, `E08`) and `ARCHITECTURE_OUTLINE.md` (Section 6). |
| **RBAC Matrix** | No formal 4-role × resource permission matrix. | **Closed:** Complete 4-role RBAC matrix in `PRD.md` (Section 4) and enforced via negative AC tests in `FRD.md`. |
| **API Completeness** | Missing CRUD, pause/resume, audio snippet, Excel import, template, retention APIs. | **Closed:** Complete REST + WebSocket contract table in `ARCHITECTURE_OUTLINE.md` (Section 6). |
| **Error & Edge States** | Missing GPU OOM, LLM invalid JSON, screen-lock, concurrent edit, corrupt `.docx` template, deletion retry specs. | **Closed:** Explicit error envelopes, fallback behavior, optimistic locking, and UI states (`Loading / Empty / Error / Permission Denied`) specified in `FRD.md`, `ARCHITECTURE_OUTLINE.md`, and `MODULES_AND_PAGES.md`. |
| **Existing BE Preservation** | Risk of breaking `suitenumerique/meet` v1.42.0 features. | **Closed (Q1):** Strict additive namespace (`/api/v1.0/hopro/...`), zero deletion of existing models/endpoints/OIDC/LiveKit/recording/E2EE. |
| **AI / Pipeline Spikes** | Gipformer + `sherpa-onnx` compatibility, real ViMD Quảng Ngãi error share, LM `α`/`λ`, GPU concurrency unverified. | **Mitigated (Q2):** MVP builds against pluggable mock adapters; AI Engineer (`hoang`) owns real-model spikes and swaps adapters via env config. |
| **Legal & Dataset Licensing** | VNTC/LSVSC/ViMD licenses, Group 12 citation, counsel review of Luật 91/2025, NĐ 356/2025, Luật 134/2025 unconfirmed. | **Tracked:** Documented as explicit legal/compliance risks & pre-pilot gates in `PRD.md` (Section 7). |
| **BSR Glossary Seed** | Only 6 sample terms in `G1.dc.html`. | **Tracked:** Seed loader + Excel bulk import (`FR-037`) included in `E08` so domain terms can be loaded immediately once curated. |
