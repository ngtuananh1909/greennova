# Modules, Epics & Pages Specification — HopRo (BSR05)

- **Project:** HopRo (`hopro-bsr05`)
- **Version:** 1.0 (Stage A — Complete 158-Artboard + 3 Gap-View Mapping)
- **Date:** 2026-12-29
- **Coverage:** Epics `E01..E08` | Pages `PAGE-001..PAGE-030` | **158 / 158** `design/*.dc.html` artboards mapped + **3** new required views (`PAGE-028..PAGE-030`)

---

## 1. Epic-to-Module Summary

| Epic | Module Name | Pages | Artboards Mapped | Linked FRs |
|---|---|---|---|---|
| **E01** | Dual Auth, Account Governance & RBAC | `PAGE-001..PAGE-003`, `PAGE-024` | `Main`, `A2–A11`, `B3–B6`, `G8–G12` (20) | `FR-001..FR-005` |
| **E02** | Voice Consent, 13-Group Enrollment & Profile | `PAGE-004..PAGE-007` | `B1–B2`, `B7–B22` (18) | `FR-006..FR-010` |
| **E03** | Meeting Lifecycle, Docs & Terminology | `PAGE-013..PAGE-016` | `C1`, `E1–E20` (21) | `FR-011..FR-015` |
| **E04** | Consent Lobby, Live Room & Deduplication | `PAGE-008..PAGE-012`, `PAGE-017` | `C2–C10`, `D1–D24`, `E21–E29` (42) | `FR-016..FR-021` |
| **E05** | Real-Time ASR, Phonetic Correction & 5 Detectors | *(embedded in `PAGE-010..PAGE-012`, `PAGE-017`)* | `D3–D4`, `D15–D16`, `E22`, `E26` *(shared)* | `FR-022..FR-026` |
| **E06** | Post-Meeting Pipeline & Participant Pending Words | `PAGE-018..PAGE-019` | `E30–E31`, `F1–F8` (10) | `FR-027..FR-031` |
| **E07** | Minutes Drafting, Cross-Check, Signing & Export | `PAGE-020..PAGE-022`, `PAGE-028`, `PAGE-030` | `F9–F30` (22) + 2 new views | `FR-032..FR-036` |
| **E08** | Admin Dictionary, Learned Queue, Templates, Retention & DS | `PAGE-023`, `PAGE-025..PAGE-027`, `PAGE-029` | `G1–G7`, `G13–G17`, `H1–H10`, `Z1–Z3` (25) + 1 new view | `FR-037..FR-042` |
| **Total** | **8 Epics** | **30 Pages** | **158 / 158 artboards + 3 new views** | **`FR-001..FR-042`** |

---

## 2. Detailed Page Catalog (`PAGE-001` – `PAGE-030`)

### E01 — Authentication & Account Preferences

#### `PAGE-001` — Login (Employee ID + OIDC)
- **Route:** `/login` | **Epic:** `E01` | **deviceType:** Responsive (Desktop `1440×900` + Mobile `390×844`)
- **Allowed Roles:** Public (unauthenticated)
- **Artboards (10):** `Main.dc.html` (A1), `A2.dc.html`, `A3.dc.html`, `A4.dc.html`, `A5.dc.html`, `A6.dc.html`, `A7.dc.html`, `A9.dc.html`, `A10.dc.html`, `A11.dc.html`
- **Data Sections:** HopRo brand mark, Employee ID (`Mã nhân viên`) input, password input with show/hide toggle, primary Sign In button, secondary OIDC SSO button, Forgot Password helper link.
- **Actions:** Submit Employee ID credentials; launch Keycloak OIDC redirect; open Forgot Password dialog (`A7` — contact Admin).
- **UI States:**
  - *Loading:* Disabled inputs + spinner inside Sign In button (`A5`, `A11`).
  - *Empty:* Validation hints under empty Employee ID / password (`A3`).
  - *Error:* Invalid credentials banner (`A4`, `A10`); 5× failure 15-minute lockout countdown banner (`A6`).
  - *Permission Denied:* Already authenticated users redirect to role home (`B1`/`E1`/`F22`/`G1`).
- **Linked FR / AC:** `FR-001`, `FR-002` | `AC-001..AC-004`

#### `PAGE-002` — First-Time Password Change
- **Route:** `/change-password` | **Epic:** `E01` | **deviceType:** Responsive (Desktop + Mobile)
- **Allowed Roles:** Authenticated with `must_change_password=true`
- **Artboards (1):** `A8.dc.html`
- **Data Sections:** Current temporary password field, new password field, confirm password field, inline rule checklist (`≥8 chars`, lowercase, `≥1 digit`).
- **Actions:** Submit new password; logout.
- **UI States:** *Loading:* Button spinner. *Empty:* Disabled submit until required fields filled. *Error:* Rule violation or mismatch inline red message. *Permission Denied:* Redirects to `/login` if unauthenticated, or role home if `must_change_password=false`.
- **Linked FR / AC:** `FR-003` | `AC-005`, `AC-006`

#### `PAGE-003` — Account, Font Scale & Logout
- **Route:** `/account` | **Epic:** `E01` | **deviceType:** Responsive (Mobile-first `390×844` + Desktop)
- **Allowed Roles:** `Participant`, `Secretary`, `Chair`, `Admin`
- **Artboards (4):** `B3.dc.html`, `B4.dc.html`, `B5.dc.html`, `B6.dc.html`
- **Data Sections:** User identity card (full name, Employee ID, department, role badge), Font Scale selector (`Vừa 1.0×`, `Lớn 1.2×`, `Rất lớn 1.35×`), Voice Profile shortcut, Logout button.
- **Actions:** Change font scale (live preview + persist); open Logout confirmation dialog (`B6`); confirm logout.
- **UI States:** *Loading:* Profile skeleton. *Empty:* N/A. *Error:* Preference save toast error with retry. *Permission Denied:* Redirects to `/login`.
- **Linked FR / AC:** `FR-005`, `FR-042` | `AC-010`, `AC-083`

---

### E02 — Participant Home, Voice Consent & 13-Group Enrollment

#### `PAGE-004` — Participant Home
- **Route:** `/home` | **Epic:** `E02` | **deviceType:** Responsive (Mobile-first `390×844` + Desktop)
- **Allowed Roles:** `Participant`, `Secretary`, `Chair`
- **Artboards (3):** `B1.dc.html`, `B2.dc.html`, `B17.dc.html`
- **Data Sections:** Voice profile status banner (unenrolled CTA vs enrolled summary `B17`), upcoming meetings list, bottom/side nav with pending-words badge count.
- **Actions:** Start voice enrollment; open upcoming meeting detail (`C1`); open pending words (`F1`); open Account (`B3`).
- **UI States:** *Loading:* Card skeletons. *Empty:* Zero upcoming meetings illustration/card (`B2`). *Error:* Fetch retry banner. *Permission Denied:* `Admin` redirects to `/admin/terms`.
- **Linked FR / AC:** `FR-006` | `AC-011`, `AC-012`

#### `PAGE-005` — Voice Consent & Microphone Permission
- **Route:** `/voice/consent` | **Epic:** `E02` | **deviceType:** Responsive (Mobile-first + Desktop)
- **Allowed Roles:** `Participant`, `Secretary`, `Chair`, `Admin` (self)
- **Artboards (4):** `B7.dc.html`, `B8.dc.html`, `B9.dc.html`, `B10.dc.html`
- **Data Sections:** Plain-language disclosure (Luật 91/2025 Điều 9 & 25), Checkbox 1 (required: create/store voice profile), Checkbox 2 (optional: anonymized model improvement), Continue CTA.
- **Actions:** Check/uncheck consents (`B8`); trigger browser mic permission prompt (`B9`); retry mic check from blocked recovery screen (`B10`).
- **UI States:** *Loading:* Submitting consent spinner. *Empty:* Both checkboxes strictly unchecked on load (`B7`). *Error:* Mic permission blocked guide (`B10`) or consent API error. *Permission Denied:* Redirects to `/login`.
- **Linked FR / AC:** `FR-007`, `FR-008` | `AC-013..AC-015`

#### `PAGE-006` — 13-Sentence / Round 2 Voice Enrollment Flow
- **Route:** `/voice/enroll` | **Epic:** `E02` | **deviceType:** Responsive (Mobile-first + Desktop)
- **Allowed Roles:** Authenticated with active voice consent
- **Artboards (8):** `B11.dc.html`, `B12.dc.html`, `B13.dc.html`, `B14.dc.html`, `B15.dc.html`, `B16.dc.html`, `B18.dc.html` *(plus `B17` return)*
- **Data Sections:** Progress bar (`1/13` → Round 2 dynamic `B15`, max 39), 30px sentence card (target words never highlighted), live audio level meter (`.lv`), record/stop/playback/re-record controls.
- **Actions:** Start/stop recording (`B11–B12`); listen back & submit (`B13`); re-record on low volume (`B14`); exit midway confirmation (`B18`); finish (`B16`).
- **UI States:** *Loading:* Uploading & scoring sentence spinner. *Empty:* Ready-to-record prompt (`B11`). *Error:* *"Tiếng quá nhỏ"* alert (`B14`); network retry. *Permission Denied:* Redirects to `/voice/consent` if consent missing (`AC-014`).
- **Linked FR / AC:** `FR-008`, `FR-009` | `AC-016..AC-018`

#### `PAGE-007` — Personal Voice Profile & Deletion
- **Route:** `/voice/profile` | **Epic:** `E02` | **deviceType:** Responsive (Mobile-first + Desktop)
- **Allowed Roles:** Authenticated (own profile only)
- **Artboards (4):** `B19.dc.html`, `B20.dc.html`, `B21.dc.html`, `B22.dc.html`
- **Data Sections:** Enrollment summary, collapsible list of 13 phonetic groups (`B19`) with probability & measured counts (`B20`), Re-enroll button, Delete Voice Profile destructive button.
- **Actions:** Expand any of 13 groups; start re-enrollment; open Delete Confirmation modal (`B21`); confirm deletion (`B22`).
- **UI States:** *Loading:* Profile skeleton. *Empty:* Post-deletion / unenrolled state (`B22`) with enroll CTA. *Error:* Deletion failure alert. *Permission Denied:* Strict self-only access (`AC-020`).
- **Linked FR / AC:** `FR-010` | `AC-019`, `AC-020`

---

### E04 — Meeting Lobby & Live Room (and E05 Live Transcript/Provenance)

#### `PAGE-008` — Upcoming Meeting Detail (Participant)
- **Route:** `/meetings/:id/preview` | **Epic:** `E03` | **deviceType:** Responsive (Mobile-first + Desktop)
- **Allowed Roles:** Invited `Participant`, `Secretary`, `Chair`
- **Artboards (1):** `C1.dc.html`
- **Data Sections:** Meeting title, date/time, mode (`in_room`/`online`/`hybrid`), Chair & Secretary names, participant count, Join Lobby CTA.
- **Actions:** Navigate to Consent Lobby (`C2`/`C8`).
- **UI States:** *Loading:* Detail skeleton. *Empty:* Cancelled meeting banner. *Error:* 404 meeting not found. *Permission Denied:* 403 for uninvited users / Admin.
- **Linked FR / AC:** `FR-011` | `AC-021`, `AC-022`

#### `PAGE-009` — Pre-Join Recording Consent Lobby & Mic Test
- **Route:** `/meetings/:id/lobby` | **Epic:** `E04` | **deviceType:** Responsive (Mobile `390×844` + Desktop `1440×900`)
- **Allowed Roles:** Invited `Participant`, `Secretary`, `Chair`
- **Artboards (9):** `C2.dc.html`, `C3.dc.html`, `C4.dc.html`, `C5.dc.html`, `C6.dc.html`, `C7.dc.html`, `C8.dc.html`, `C9.dc.html`, `C10.dc.html`
- **Data Sections:** Recording disclosure & retention period, un-prechecked consent checkbox (`C2`/`C8`), 5-second mic level test (`C3`/`C9`), mic/speaker selector (`C10`), in-room speaker-mute indicator.
- **Actions:** Grant recording consent; decline recording (`C4` exit); switch mic (`C10`); enter room (or wait for Secretary `C6`, or late-join active recording `C7`).
- **UI States:** *Loading:* Fetching LiveKit token & expanding speaker terms. *Empty:* Consent unchecked, Join disabled. *Error:* No mic signal (`C5`); declined consent exit (`C4`). *Permission Denied:* Unconsented API join blocked (`403 RECORDING_CONSENT_REQUIRED`).
- **Linked FR / AC:** `FR-015`, `FR-016`, `FR-021` | `AC-029..AC-032`, `AC-042`

#### `PAGE-010` — Live Meeting Room (Mobile)
- **Route:** `/meetings/:id/room` (mobile viewport) | **Epic:** `E04`, `E05` | **deviceType:** Mobile (`390×844`)
- **Allowed Roles:** Consented invited `Participant`, `Secretary`, `Chair`
- **Artboards (10):** `D1.dc.html`, `D2.dc.html`, `D3.dc.html`, `D4.dc.html`, `D5.dc.html`, `D6.dc.html`, `D7.dc.html`, `D8.dc.html`, `D9.dc.html`, `D10.dc.html`
- **Data Sections:** Dark `#16181d` meeting header with red `.rec` indicator, 3 tabs (`Lời nói` `D1`, `Kết luận` `D5`, `Người dự` `D6`), interactive `.wd.doi`/`.wd.nghi` word popovers (`D3`, `D4`), mute/leave control bar (`D2`, `D7`).
- **Actions:** Toggle mute; tap highlighted words to inspect original/candidates/provenance; switch tabs; confirm leave (`D7` → `D8`).
- **UI States:** *Loading:* Connecting to LiveKit + WS. *Empty:* Waiting for first speech segment. *Error:* Offline/reconnecting banner (`D9`); screen-lock mic warning. *Permission Denied:* Unconsented user redirected to `/lobby`. *Ended:* Meeting ended summary (`D10`).
- **Linked FR / AC:** `FR-017`, `FR-018`, `FR-021`, `FR-025`, `FR-026` | `AC-033..AC-036`, `AC-041`, `AC-049..AC-051`

#### `PAGE-011` — Live Meeting Room (Desktop Video + Side Panel)
- **Route:** `/meetings/:id/room` (desktop viewport) | **Epic:** `E04`, `E05` | **deviceType:** Desktop (`1440×900`)
- **Allowed Roles:** Consented invited `Participant`, `Secretary`, `Chair`
- **Artboards (12):** `D11.dc.html`, `D12.dc.html`, `D13.dc.html`, `D14.dc.html`, `D15.dc.html`, `D16.dc.html`, `D17.dc.html`, `D18.dc.html`, `D19.dc.html`, `D20.dc.html`, `D21.dc.html`, `D22.dc.html`
- **Data Sections:** Dark `#16181d` LiveKit participant grid (`.tile.talk` `#4fc07a` ring), collapsible right panel (`Lời nói` `D11`, closed `D12`, `Kết luận` `D13`, `Người dự` `D14`), transcript search (`D15`), word provenance popover (`D16`), control bar (mute `D17`, mic/speaker picker `D18`, screen share picker/view `D19–D20`, raise hand `D21`, more menu `D22`).
- **Actions:** Toggle side panel; search transcript; inspect word provenance; share screen; raise hand; change devices; toggle remote-audio playback designation (if in-room).
- **UI States:** *Loading:* LiveKit room join skeleton. *Empty:* No conclusions / no search hits. *Error:* E2EE incompatible alert; WS reconnect banner. *Permission Denied:* Unconsented redirect to `/lobby`.
- **Linked FR / AC:** `FR-017`, `FR-018`, `FR-025`, `FR-026` | `AC-033..AC-036`, `AC-049..AC-052`

#### `PAGE-012` — Leave & Ended Meeting States (Desktop)
- **Route:** `/meetings/:id/room` (leave/ended overlays) | **Epic:** `E04` | **deviceType:** Desktop (`1440×900`)
- **Allowed Roles:** Consented invited `Participant`, `Secretary`, `Chair`
- **Artboards (2):** `D23.dc.html`, `D24.dc.html`
- **Data Sections:** Leave confirmation modal (`D23`), left/ended summary card (`D24`) with Rejoin or Return Home buttons.
- **Actions:** Confirm leave; rejoin meeting; return to role home.
- **UI States:** *Loading:* Disconnecting. *Empty/Error:* N/A. *Permission Denied:* N/A.
- **Linked FR / AC:** `FR-017` | `AC-033`

---

### E03 & E04 — Secretary / Chair Meeting Management & Live Console

#### `PAGE-013` — Secretary / Chair Meetings Dashboard
- **Route:** `/meetings` | **Epic:** `E03` | **deviceType:** Responsive (Desktop-first `1440×900` + Mobile)
- **Allowed Roles:** `Secretary`, `Chair`
- **Artboards (6):** `E1.dc.html`, `E2.dc.html`, `E3.dc.html`, `E4.dc.html`, `E5.dc.html`, `E6.dc.html`
- **Data Sections:** Sidebar nav, search box, status filter pills (`E3`), meetings table with row action menu (`E2`), Create Meeting primary button.
- **Actions:** Filter/search meetings; open detail (`E7`); launch Create Meeting wizard (`E8`); open live console (`E21`); confirm cancel meeting (`E6`).
- **UI States:** *Loading:* Table skeleton. *Empty:* Zero meetings (`E5`) or zero search results (`E4`). *Error:* Fetch/cancel error banner. *Permission Denied:* `Participant` redirects to `/home`; `Admin` receives `403`.
- **Linked FR / AC:** `FR-011` | `AC-021`, `AC-022`

#### `PAGE-014` — Meeting Detail (Pre/Post Meeting)
- **Route:** `/meetings/:id` | **Epic:** `E03` | **deviceType:** Responsive (Desktop-first + Mobile)
- **Allowed Roles:** Assigned `Secretary`, `Chair`
- **Artboards (1):** `E7.dc.html`
- **Data Sections:** Meeting metadata, mode, retention deadline, participant consent status list, uploaded documents, meeting terminology list, action buttons (Edit, Open Console, View Minutes).
- **Actions:** Edit terms; open live console; jump to draft minutes; cancel meeting.
- **UI States:** *Loading:* Detail skeleton. *Empty:* No documents uploaded. *Error:* 404/network error. *Permission Denied:* 403 for non-assigned users / Admin.
- **Linked FR / AC:** `FR-011`, `FR-014` | `AC-021`, `AC-027`, `AC-028`

#### `PAGE-015` — Create Meeting Wizard — Steps 1 & 2 (Metadata & Participants)
- **Route:** `/meetings/new` (Steps 1–2) | **Epic:** `E03` | **deviceType:** Responsive (Desktop-first + Mobile for Secretary & Chair)
- **Allowed Roles:** `Secretary`, `Chair`
- **Artboards (7):** `E8.dc.html`, `E9.dc.html`, `E10.dc.html`, `E11.dc.html`, `E12.dc.html`, `E13.dc.html`, `E20.dc.html`
- **Data Sections:** 3-step indicator (`.step`), Step 1 form (`E8`) with calendar date picker (`E9`), time list picker (`E10`), meeting mode (`in_room`/`online`/`hybrid`), conditional audio retention override selector, Step 2 searchable participant roster (`E12`, `E13`) with Chair/Secretary/Participant assignment.
- **Actions:** Pick date/time; select participants; advance to Step 3; exit-while-creating confirmation (`E20`).
- **UI States:** *Loading:* Searching directory. *Empty:* Fresh Step 1 (`E8`). *Error:* Missing required fields inline errors (`E11`). *Permission Denied:* `Participant`/`Admin` receive `403`.
- **Linked FR / AC:** `FR-012` | `AC-023`, `AC-024`

#### `PAGE-016` — Create Meeting Wizard — Step 3 (Documents, Terms & Invites)
- **Route:** `/meetings/new` (Step 3) | **Epic:** `E03` | **deviceType:** Responsive (Desktop-first + Mobile)
- **Allowed Roles:** `Secretary`, `Chair`
- **Artboards (6):** `E14.dc.html`, `E15.dc.html`, `E16.dc.html`, `E17.dc.html`, `E18.dc.html`, `E19.dc.html`
- **Data Sections:** Drag-and-drop upload zone (`.docx`/`.xlsx`/`.pdf`, max 20 MB `E14`), upload progress (`E15`), auto-extracted terminology chips/table (`E16`), Add Manual Term dialog (`E18`), Invites Sent confirmation (`E19`).
- **Actions:** Upload documents; remove/edit/add meeting terms; finalize & dispatch invites (`E19`).
- **UI States:** *Loading:* File upload & term extraction progress (`E15`). *Empty:* No documents yet (`E14`). *Error:* Oversized/corrupt/unsupported file banner (`E17`). *Permission Denied:* `403` for non-creators.
- **Linked FR / AC:** `FR-013`, `FR-014` | `AC-025..AC-028`

#### `PAGE-017` — Secretary Live Console
- **Route:** `/meetings/:id/console` | **Epic:** `E04`, `E05` | **deviceType:** Desktop-first (`1440×900`, responsive tablet/mobile)
- **Allowed Roles:** Assigned `Secretary`
- **Artboards (9):** `E21.dc.html`, `E22.dc.html`, `E23.dc.html`, `E24.dc.html`, `E25.dc.html`, `E26.dc.html`, `E27.dc.html`, `E28.dc.html`, `E29.dc.html`
- **Data Sections:** Pre-meeting readiness bar (`E21`), live recording timer & Pause/End buttons (`E22`, `E28`, `E29`), live speaker-attributed transcript with `.wd.doi`/`.wd.nghi`, "Uncertain only" filter toggle (`E26`), conclusion marking bar with assignee (`E24`) & due-date (`E25`) pickers (`E23`), participant mic/connection status panel with disconnect alert (`E27`).
- **Actions:** Start / Pause / Resume / End recording (with `E29` confirm); mark segment as conclusion; filter uncertain words; inspect word popovers.
- **UI States:** *Loading:* Starting recording / dispatching LiveKit agents. *Empty:* Pre-meeting waiting state (`E21`). *Error:* Participant disconnected alert (`E27`); WS reconnect banner. *Permission Denied:* `Chair`/`Participant`/`Admin` receive `403`.
- **Linked FR / AC:** `FR-019`, `FR-020`, `FR-021`, `FR-025`, `FR-026` | `AC-037..AC-041`, `AC-049..AC-051`

---

### E06 — Post-Meeting Processing & Participant Pending Words

#### `PAGE-018` — Post-Meeting Processing & Draft Ready
- **Route:** `/meetings/:id/processing` | **Epic:** `E06` | **deviceType:** Responsive (Desktop-first + Mobile)
- **Allowed Roles:** Assigned `Secretary`, `Chair`
- **Artboards (2):** `E30.dc.html`, `E31.dc.html`
- **Data Sections:** Step progress indicator (`luật số` → Constrained LLM review → Draft minutes → Cross-check) (`E30`), Draft Ready summary card with count of uncertain / `LLM đoán` / mismatch spots and Open Minutes CTA (`E31`).
- **Actions:** Poll/receive WS completion; navigate to Minutes Review Desk (`F10` / `PAGE-020`).
- **UI States:** *Loading:* Animated pipeline step progress (`E30`). *Empty:* N/A. *Error:* Partial fallback notice if LLM timed out (draft still openable). *Permission Denied:* `403` for non-assigned users / Admin.
- **Linked FR / AC:** `FR-027`, `FR-028`, `FR-031` | `AC-053..AC-056`, `AC-061`, `AC-062`

#### `PAGE-019` — Participant Pending Words ("Việc của tôi")
- **Route:** `/pending-words` | **Epic:** `E06` | **deviceType:** Responsive (Mobile-first `390×844` + Desktop)
- **Allowed Roles:** `Participant`, `Secretary`, `Chair` (own spoken uncertain words only)
- **Artboards (8):** `F1.dc.html`, `F2.dc.html`, `F3.dc.html`, `F4.dc.html`, `F5.dc.html`, `F6.dc.html`, `F7.dc.html`, `F8.dc.html`
- **Data Sections:** Pending items list grouped by meeting (max 10/meeting, 24h countdown `F1`), sentence context card with highlighted uncertain word (`F2`), inline audio player `.aud` (`F3`), radio candidate choices (`F4`), custom word input (`F5`), completion screen (`F6`), empty state (`F7`), 24h expired notice (`F8`).
- **Actions:** Play audio snippet; select candidate or enter custom word; confirm & advance.
- **UI States:** *Loading:* Queue skeleton. *Empty:* No pending words (`F7`) or all answered (`F6`). *Error:* 24h expired (`F8`, `410 Gone`); audio unavailable notice. *Permission Denied:* Cannot resolve another speaker's word (`AC-060`).
- **Linked FR / AC:** `FR-029`, `FR-030` | `AC-057..AC-060`

---

### E07 — Minutes Review, `LLM đoán` Approval, Signing & Export

#### `PAGE-020` — Secretary Minutes List & Review Desk
- **Route:** `/minutes` and `/minutes/:id/review` | **Epic:** `E07` | **deviceType:** Desktop-first (`1440×900`, responsive)
- **Allowed Roles:** Assigned `Secretary` (read-only preview for `Chair`)
- **Artboards (13):** `F9.dc.html`, `F10.dc.html`, `F11.dc.html`, `F12.dc.html`, `F13.dc.html`, `F14.dc.html`, `F15.dc.html`, `F16.dc.html`, `F17.dc.html`, `F18.dc.html`, `F19.dc.html`, `F20.dc.html`, `F21.dc.html`
- **Data Sections:** Minutes list (`F9`), split review workspace with watermark `"bản gỡ tự động, chưa kiểm tra"`, serif `.doc` minutes editor (`F14`), spot navigator (`F10`, red cross-check mismatch `F12`, all reviewed `F15`), audio snippet player (`F11`, disabled post-deletion `F21`), Full Transcript tab (`F13`), Send-for-Signing modal (`F16`), status banners (`waiting_sign` `F17`, `returned` with Chair reason `F18`, `signed` `F19`), Export modal `.docx`/`.pdf` (`F20`).
- **Actions:** Navigate & resolve spots; play audio; edit minutes inline (with optimistic version check); approve & send to Chair (`F16`); export `.docx` or `.pdf` (`F20`).
- **UI States:** *Loading:* Minutes & audio skeleton. *Empty:* No minutes yet (`F9`). *Error:* `409 VERSION_CONFLICT` reload prompt; `409 UNAPPROVED_LLM_GUESS_REMAINING` blocker; `410 AUDIO_DELETED` degraded banner (`F21`). *Permission Denied:* `Admin` & `Participant` receive `403`.
- **Linked FR / AC:** `FR-032..FR-036` | `AC-063..AC-068`, `AC-071`, `AC-072`

#### `PAGE-021` — Chair Signing Queue & Decision (Mobile)
- **Route:** `/signing` and `/signing/:id` (mobile viewport) | **Epic:** `E07` | **deviceType:** Mobile (`390×844`)
- **Allowed Roles:** Assigned `Chair`
- **Artboards (9):** `F22.dc.html`, `F23.dc.html`, `F24.dc.html`, `F25.dc.html`, `F26.dc.html`, `F27.dc.html`, `F28.dc.html`, `F29.dc.html`, `F30.dc.html`
- **Data Sections:** Pending signing queue (`F22`, empty `F30`), 3-conclusion executive summary (`F23`), full serif `.doc` minutes view (`F24`), conclusion source audio player (`F25`), Sign confirmation (`F26` → `F27`), Return with mandatory reason form (`F28` → `F29`).
- **Actions:** Read conclusions/full doc; play source audio; Sign minutes; Return minutes with reason; export signed file.
- **UI States:** *Loading:* Queue/doc skeleton. *Empty:* Nothing awaiting signature (`F30`). *Error:* Empty return reason validation; audio deleted notice. *Permission Denied:* Non-Chair receives `403`.
- **Linked FR / AC:** `FR-035`, `FR-036` | `AC-069..AC-072`

#### `PAGE-022` — System Flow Overview (Internal Reference / Onboarding Docs)
- **Route:** `/docs/flows` (internal/dev reference only) | **Epic:** `E08` | **deviceType:** Desktop (`1960×N`)
- **Allowed Roles:** Internal design reference (not exposed as production nav)
- **Artboards (3):** `Z1.dc.html`, `Z2.dc.html`, `Z3.dc.html`
- **Data Sections:** Visual swimlanes for Participant (`Z1`), Secretary (`Z2`), Chair & Admin (`Z3`).
- **Actions:** Reference only.
- **UI States:** *Loading:* N/A (static). *Empty:* N/A. *Error:* N/A. *Permission Denied:* `404` in production builds.
- **Linked FR / AC:** `FR-004`, `FR-042` | `AC-007`, `AC-083`

---

### E08 — Administration & Design System

#### `PAGE-023` — Admin Terminology Dictionary & Excel Import
- **Route:** `/admin/terms` | **Epic:** `E08` | **deviceType:** Desktop-first (`1440×900`, responsive)
- **Allowed Roles:** `Admin` (read-only lookup for `Secretary`/`Chair`)
- **Artboards (7):** `G1.dc.html`, `G2.dc.html`, `G3.dc.html`, `G4.dc.html`, `G5.dc.html`, `G6.dc.html`, `G7.dc.html`
- **Data Sections:** Tabs (`Bảng thuật ngữ` | `Chờ duyệt cách đọc` → `PAGE-029` | `Đơn vị đo`), search bar, terms table (`G1`), Add/Edit drawer (`G3`), Excel import button, delete confirmation (`G5`), saved (`G6`) and undo-delete (`G7`) toasts.
- **Actions:** Create/edit/delete terms; undo delete; bulk import `.xlsx`; manage measurement units (`FR-039`).
- **UI States:** *Loading:* Table skeleton. *Empty:* Search not found (`G2`). *Error:* Duplicate term error (`G4`); invalid Excel format. *Permission Denied:* Non-Admin write returns `403`.
- **Linked FR / AC:** `FR-037`, `FR-039` | `AC-073`, `AC-074`, `AC-077`, `AC-078`

#### `PAGE-024` — Admin Account Management
- **Route:** `/admin/accounts` | **Epic:** `E01` | **deviceType:** Desktop-first (`1440×900`, responsive)
- **Allowed Roles:** `Admin`
- **Artboards (5):** `G8.dc.html`, `G9.dc.html`, `G10.dc.html`, `G11.dc.html`, `G12.dc.html`
- **Data Sections:** Accounts table (`G8`), row actions menu (`G9`), Create Account form (`G10`), one-time Temporary Password modal (`G11`), Lock/Unlock confirmation modal (`G12`).
- **Actions:** Create account; copy temp password; change role; lock/unlock account (clears 5× lockout).
- **UI States:** *Loading:* Table skeleton. *Empty:* Zero search matches. *Error:* Duplicate Employee ID (`409`). *Permission Denied:* Non-Admin receives `403`.
- **Linked FR / AC:** `FR-004`, `FR-005` | `AC-002`, `AC-009`

#### `PAGE-025` — Admin Word Minutes Templates
- **Route:** `/admin/templates` | **Epic:** `E08` | **deviceType:** Desktop-first (`1440×900`, responsive)
- **Allowed Roles:** `Admin`
- **Artboards (2):** `G13.dc.html`, `G14.dc.html`
- **Data Sections:** Templates list with active badge (`G13`), `.docx` upload zone, automated placeholder validation checklist (`G14`).
- **Actions:** Upload `.docx`; inspect placeholder check; set active default; delete unused template.
- **UI States:** *Loading:* Uploading & validating `.docx`. *Empty:* Default built-in template notice. *Error:* Corrupt `.docx` or missing required placeholders report (`G14`). *Permission Denied:* Non-Admin receives `403`.
- **Linked FR / AC:** `FR-040` | `AC-079`, `AC-080`

#### `PAGE-026` — Admin Audio Retention Policy & Deletion Log
- **Route:** `/admin/retention` | **Epic:** `E08` | **deviceType:** Desktop-first (`1440×900`, responsive)
- **Allowed Roles:** `Admin`
- **Artboards (3):** `G15.dc.html`, `G16.dc.html`, `G17.dc.html`
- **Data Sections:** Retention preset radio cards (`3 / 7 / 14 days`, `G15`), toggle *"Cho thư ký chọn hạn khác khi tạo cuộc họp"*, change confirmation modal (`G16`), saved banner (`G17`), and read-only Audio Deletion Audit Log table (metadata only: meeting ID, audio ID, scheduled/executed timestamps, outcome).
- **Actions:** Update global retention days; toggle Secretary override; filter deletion audit log.
- **UI States:** *Loading:* Policy/log skeleton. *Empty:* No deletion events yet. *Error:* Save error banner. *Permission Denied:* Non-Admin receives `403`.
- **Linked FR / AC:** `FR-041` | `AC-081`, `AC-082`

#### `PAGE-027` — Design System Component Showcase (Dev / Storybook)
- **Route:** `/dev/design-system` (dev-only) | **Epic:** `E08` | **deviceType:** Desktop (`1440×N`)
- **Allowed Roles:** Dev environment only
- **Artboards (10):** `H1.dc.html`, `H2.dc.html`, `H3.dc.html`, `H4.dc.html`, `H5.dc.html`, `H6.dc.html`, `H7.dc.html`, `H8.dc.html`, `H9.dc.html`, `H10.dc.html`
- **Data Sections:** Buttons (`H1`), inputs (`H2`), selects/date/time (`H3`), choices/toggles/tabs (`H4`), dialogs/sheets/menus (`H5`), notices/tags/skeletons (`H6`), tables/files/audio (`H7`), transcript & word highlight variants (`H8`), meeting room controls (`H9`), tokens (`H10`).
- **UI States:** *Loading:* N/A (static). *Empty:* N/A. *Error:* N/A. *Permission Denied:* `404` in production builds.
- **Linked FR / AC:** `FR-042` | `AC-083`, `AC-084`

---

### New / Gap Views Added per Gate 1 Decisions (`PAGE-028` – `PAGE-030`)

#### `PAGE-028` — Secretary `LLM đoán` & `luật số` Provenance Review Panel *(New — Gap #2 & #4)*
- **Route:** `/minutes/:id/review` (integrated drawer/panel & filter tab) | **Epic:** `E07` | **deviceType:** Desktop-first (responsive)
- **Allowed Roles:** Assigned `Secretary`
- **Artboards:** Extends `F10–F15` + `H8`
- **Data Sections:** Dedicated filter pill for **`LLM đoán`** (count badge) and **`luật số`** (count badge); per-span provenance card showing: original ASR text, replacement/guess, source tag (`máy` / `luật số` / `LLM chọn` / `LLM đoán` / `người nói`), ±2 sentence context, audio snippet player, and mandatory **Approve** / **Reject (Keep Original)** / **Edit Custom** buttons for every `LLM đoán`.
- **Actions:** Approve or reject each `LLM đoán` item (unlocks Send-for-Signing); inspect `luật số` conversions; override any AI change.
- **UI States:** *Loading:* Span list skeleton. *Empty:* *"Không còn từ LLM đoán chờ duyệt"* green check banner. *Error:* `409 UNAPPROVED_LLM_GUESS_REMAINING` jumps directly to first pending `LLM đoán`. *Permission Denied:* `403` for non-Secretary.
- **Linked FR / AC:** `FR-027`, `FR-028`, `FR-034` | `AC-053..AC-056`, `AC-067`

#### `PAGE-029` — Admin Self-Learning Pending-Readings Queue (`cach_doc_hoc_duoc`) *(New — Gap #3)*
- **Route:** `/admin/terms/pending` (tab inside `/admin/terms`) | **Epic:** `E08` | **deviceType:** Desktop-first (responsive)
- **Allowed Roles:** `Admin`
- **Artboards:** Extends `G1–G7`
- **Data Sections:** Queue table listing: linked canonical term (`thuat_ngu.canonical_text`), ASR-heard syllable string (`heard_syllables`, text-only badge confirming zero audio stored), `hit_count` (sorted descending), first/last seen timestamps, and Approve / Reject action buttons.
- **Actions:** Approve (promotes string into `thuat_ngu.learned_readings` with toast confirmation); Reject (permanently deletes row with confirmation).
- **UI States:** *Loading:* Table skeleton. *Empty:* *"Chưa có cách đọc học được chờ duyệt"*. *Error:* Conflict/retry toast. *Permission Denied:* Non-Admin receives `403`.
- **Linked FR / AC:** `FR-038` | `AC-075`, `AC-076`

#### `PAGE-030` — Chair Desktop Signing Desk & Responsive Meeting Creation Parity *(New — Gap #5)*
- **Route:** `/signing` and `/signing/:id` (desktop viewport `1440×900`) | **Epic:** `E07`, `E03` | **deviceType:** Desktop (`1440×900`)
- **Allowed Roles:** Assigned `Chair`
- **Artboards:** Desktop companion to `F22–F30` (using `app` sidebar shell from `E1`/`F9`) + Create Meeting CTA routing to `PAGE-015`
- **Data Sections:** Left sidebar (Pending Signing Queue with count badge, My Meetings, Create Meeting button), split main canvas showing 3-conclusion cards + inline audio playback on the left and full serif `.doc` minutes on the right, sticky Sign / Return action bar.
- **Actions:** Sign minutes (`POST .../sign`); Return with mandatory reason (`POST .../return`); play conclusion source audio; export `.docx`/`.pdf`; create new meeting.
- **UI States:** *Loading:* Split-pane skeleton. *Empty:* Zero pending signatures card. *Error:* Empty reason validation; `410 AUDIO_DELETED` notice. *Permission Denied:* Non-Chair receives `403`.
- **Linked FR / AC:** `FR-012`, `FR-035`, `FR-036` | `AC-023`, `AC-069..AC-072`
