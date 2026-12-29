# Design System Specification — HopRo (BSR05)

- **Project:** HopRo (`hopro-bsr05`)
- **Version:** 1.0 (Canonical `hopro.css` → Panda CSS Mapping)
- **Date:** 2026-12-29
- **Canonical Source:** `docs/Tài liệu/design/hopro.css` & `docs/Tài liệu/design/H1.dc.html..H10.dc.html`
- **Target Implementation:** `src/frontend/panda.config.ts` (Panda CSS 1.11.1 + `react-aria-components` 1.20.0)

> **HARD PROHIBITION:** Do **NOT** import, reference, or copy any token from `docs/Tài liệu/design/ds/itzone/tokens.json` (specifically the leftover IT-Zone blue `#4e61f6`). `design/hopro.css` is the single canonical visual source of truth for HopRo.

---

## 1. Visual Direction & Brand Principles

HopRo is designed for **high-legibility, low-stress enterprise meetings** at Binh Son Refining and Petrochemical (BSR):
- **BSR Green Identity (`#1f7a3f`):** Grounded, authoritative industrial green replacing the default DSFR blue (`#000091`/`#6A6AF4`) in `suitenumerique/meet` while keeping existing Panda CSS architecture intact.
- **Dual-Surface Ergonomics:** Clean high-contrast light surface (`#f6f7f9` canvas, `#ffffff` cards) for reading, reviewing minutes, and administration; focused dark charcoal surface (`#16181d`) exclusively for active video/audio meeting rooms (`.mt`) to reduce eye strain.
- **Editorial Serif Minutes (`.doc`):** Formal meeting minutes render in `'Times New Roman', Tinos, serif` at `17px` (`line-height: 1.6`) with bordered black tables (`#333`) matching Vietnamese official administrative document conventions (*Thể thức văn bản hành chính*).
- **Accessibility-First & Offline-Safe:** Local self-hosted fonts (`Be Vietnam Pro` + `Tinos`), 48px primary tap targets (44px icon buttons), 3px blue focus rings (`#7fa8f5`), dual-channel word highlights (never color-only), and user-selectable global font scale (`1.0× / 1.2× / 1.35×`).

---

## 2. Canonical Color Tokens (`hopro.css` → Panda CSS)

### 2.1 Brand & Semantic Light-Surface Palette

| HopRo CSS Var | Hex Value | Semantic Role | Panda CSS Token Path |
|---|---|---|---|
| `--pri` | `#1f7a3f` | Primary BSR green (buttons, active nav, tabs, checked inputs) | `colors.hopro.primary.DEFAULT` |
| `--pri-h` | `#19663a` | Primary hover | `colors.hopro.primary.hover` |
| `--pri-d` | `#114a29` | Primary active/pressed | `colors.hopro.primary.active` |
| `--pri-s` | `#eaf4ed` | Primary subtle surface (active nav bg, `.wd.ok`, `.ln.kl`, `.ban.g`) | `colors.hopro.primary.subtle` |
| `--pri-l` | `#a8d1b6` | Primary light border | `colors.hopro.primary.border` |
| `--blue` | `#2f3f9e` | Links, changed word underline (`.wd.doi`), info icon | `colors.hopro.info.DEFAULT` |
| `--blue-s` | `#edf0fb` | Info banner & `.wd.doi` background | `colors.hopro.info.subtle` |
| `--blue-l` | `#bcc5ec` | Info banner border | `colors.hopro.info.border` |
| `--red` | `#c4273a` | Destructive actions, errors, live recording dot, mismatch (`.wd.lech`) | `colors.hopro.danger.DEFAULT` |
| `--red-h` | `#a51e2f` | Danger hover / `.tag.r` text | `colors.hopro.danger.hover` |
| `--red-s` | `#fdedef` | Error banner & `.wd.lech` background | `colors.hopro.danger.subtle` |
| `--red-l` | `#f0b4bb` | Error banner & `.btn.redl` border | `colors.hopro.danger.border` |
| `--amb` | `#855000` | Warning / uncertain text & icon | `colors.hopro.warning.DEFAULT` |
| `--amb-s` | `#fff5df` | Warning banner background | `colors.hopro.warning.subtle` |
| `--amb-l` | `#e8bd5e` | Warning banner border | `colors.hopro.warning.border` |
| *(new)* `--llm` | `#5b21b6` | **`LLM đoán`** text/underline (distinct from `.doi` blue & `.nghi` amber) | `colors.hopro.llmGuess.DEFAULT` |
| *(new)* `--llm-s` | `#f3e8ff` | **`LLM đoán`** subtle background | `colors.hopro.llmGuess.subtle` |
| *(new)* `--llm-l` | `#c4b5fd` | **`LLM đoán`** border | `colors.hopro.llmGuess.border` |
| `--ink` | `#1a1d24` | Primary text | `colors.hopro.ink.DEFAULT` |
| `--ink2` | `#474d5b` | Secondary text | `colors.hopro.ink.secondary` |
| `--ink3` | `#626977` | Muted / helper text | `colors.hopro.ink.muted` |
| `--line` | `#e1e4ea` | Hairline dividers & card borders | `colors.hopro.line.DEFAULT` |
| `--line2` | `#c6cbd5` | Stronger borders (secondary buttons, tables, audio player) | `colors.hopro.line.strong` |
| `--ctl` | `#858c9b` | Input & checkbox default border | `colors.hopro.control.border` |
| `--bg` | `#f6f7f9` | App shell & mobile screen canvas | `colors.hopro.surface.canvas` |
| Focus Ring | `#7fa8f5` | `3px solid #7fa8f5; outline-offset: 2px` (`:focus-visible`) | `colors.focusRing` |

### 2.2 Dark Meeting Room Surface (`.mt`)

| Element | Hex / RGBA | Usage |
|---|---|---|
| Room Canvas (`.mt`) | `#16181d` | Active LiveKit meeting viewport background |
| Participant Tile (`.tile`) | `#2b2f38` | Video/avatar tile surface (`border-radius: 10px`) |
| Active Speaker Ring (`.tile.talk`) | `#4fc07a` | `box-shadow: 0 0 0 3px #4fc07a` |
| Control Hover / Active | `#343945` / `#2f4a3a` | `.ctl:hover` and `.ctl.on` (active toggle) |
| Muted / Off State (`.ctl.off`) | `#ff9aa4` | Muted mic icon/label on dark surface |
| Leave / End Button (`.ctl.end`) | `#c4273a` (`hover #a51e2f`) | Destructive exit/end control |
| Recording Dot (`.rec::before`) | `#e5384c` | `10px` live recording indicator |
| Nameplate Overlay (`.tile .nm`) | `rgba(10, 12, 16, 0.72)` | High-contrast speaker label over video |

---

## 3. Typography & Global Font Scaling

### 3.1 Font Families (Self-Hosted Offline in `src/frontend/src/assets/fonts/`)
- **UI Sans (`--font`):** `'Be Vietnam Pro', system-ui, sans-serif` — full Vietnamese diacritic support, bundled locally as `.woff2` (weights `400`, `500`, `600`, `700`).
- **Official Minutes Serif (`.doc`):** `'Times New Roman', 'Tinos', serif` — `Tinos` (Apache 2.0 metrically compatible with Times New Roman) bundled locally for Linux/Android/macOS parity.
- **Monospace / Timestamps:** `font-variant-numeric: tabular-nums` on `.rec` and `.aud .tm`.

### 3.2 Type Scale (Base `1.0×`)

| Role | Size | Weight | Line Height | Usage |
|---|---|---|---|---|
| Enrollment Sentence | `30px` | `600` | `1.35` | `PAGE-006` (`B11–B15`) single-sentence reading card |
| Page Title (`h1`) | `24px` (mobile bar `19px`) | `600` | `1.3` | Screen headings (`letter-spacing: -0.01em`) |
| Section Heading (`h2`) | `18px` | `600` | `1.4` | Card/modal headers (modal `20px`) |
| Subheading (`h3`) | `16px` | `600` | `1.4` | Form labels, speaker names (`.ln .n`) |
| Transcript & Mobile Body | `17px` | `400` | `1.55` | `.phn`, `.ln .tx`, `.doc` (`1.6`), `.btn.lg` |
| Desktop Body | `16px` | `400` | `1.5` | Standard desktop copy, inputs, buttons |
| Labels / Table Headers / Tags | `15px` | `500`–`600` | `1.35` | `thead th`, `.tag`, `.bn a`, timestamps |
| Badges (`.cnt`, `.bn .d b`) | `13px`–`14px` | `600` | `1.0` | Pending counts & notification dots |

### 3.3 User-Selectable Font Scale (`1.0× / 1.2× / 1.35×`)
- Persisted on `HoproUserProfile.font_scale` (`FR-005`, `B4–B5`) and applied via root data attribute `data-font-scale="1.0" | "1.2" | "1.35"` setting `--hopro-font-scale` on `<html>` (`font-size: calc(16px * var(--hopro-font-scale))`).
- All Panda CSS text styles and spacing scale via `rem` so `1.2×` (`Lớn`) and `1.35×` (`Rất lớn`) reflow cleanly without horizontal overflow on `390px` mobile viewports.

---

## 4. Dual-Channel Word Highlighting Taxonomy (`.wd`)

To satisfy WCAG accessibility (never relying on color alone) AND resolve Gap #4 (`LLM đoán` vs `đã đổi`), every marked word in transcripts and minutes uses **both background tint AND distinct underline/badge styling**:

| Class | Meaning (VI / EN) | Background | Underline / Border | Provenance Popover Badge |
|---|---|---|---|---|
| `.wd.doi` | `Đã đổi` (Auto-replaced by phonetic scorer, `luật số`, or `LLM chọn`) | `#edf0fb` (`--blue-s`) | `2px solid #2f3f9e` (`--blue`) | `Máy sửa` / `Luật số` / `LLM chọn` |
| `.wd.nghi` | `Còn nghi` (Uncertain — `0.2 ≤ p < 0.6`, D3 disagreement, ambiguous number) | `#ffefc6` | `2px dashed #a86a00` | `Còn nghi` |
| `.wd.llm` | **`LLM đoán`** *(New)* (Unapproved LLM-proposed new word; blocked from final minutes until Secretary approves) | `#f3e8ff` (`--llm-s`) | `2px dotted #5b21b6` (`--llm`) + inline `LLM` micro-tag | `LLM đoán — Chờ thư ký duyệt` |
| `.wd.lech` | `Khác với lời nói` (Cross-check mismatch in draft minutes) | `#fdedef` (`--red-s`) | `2px solid #c4273a` (`--red`) | `Lệch với bản gỡ băng` |
| `.wd.ok` | `Đã xác nhận` (Confirmed by speaker or Secretary) | `#eaf4ed` (`--pri-s`) | `2px solid #1f7a3f` (`--pri`) | `Người nói xác nhận` / `Thư ký duyệt` |
| `.wd.is-open` | Active popover focus | *(inherits)* | `box-shadow: 0 0 0 2px #1a1d24` | *(Popover open)* |

---

## 5. Layout, Spacing & Component Metrics (`H1` – `H10`)

- **Interactive Target Heights:** Default `.btn` and `.in`: `48px` (`border-radius: 8px`); `.btn.lg` / `.in.lg`: `56px`; `.btn.sm`: `40px`; icon button `.ib`: `44×44px`; checkboxes/radios: `22×22px`; toggle switch `.sw`: `44×26px`.
- **Desktop App Shell (`.app`):** Fixed `248px` left sidebar (`.side`) + fluid `.main` (`padding: 28px 36px 36px`, `gap: 20px`) on `#f6f7f9` background.
- **Mobile App Shell (`.phn`):** `60px` top bar (`.bar`), scrollable `.scr` (`padding: 16px`, `gap: 16px`), `72px` bottom navigation (`.bn`) or sticky `.cta` footer.
- **Overlays:** Centered `.dlg` (`max-width: 480px`, `border-radius: 12px`) on desktop; bottom `.sheet` (`border-radius: 16px 16px 0 0`) on mobile; `.scrim` `rgba(17, 20, 28, 0.5)`.
- **Audio Player (`.aud`):** `44px` circular primary green play/pause button, `4px` progress track with `16px` thumb, tabular-nums timer.
- **Responsive Breakpoints (`panda.config.ts`):** Preserve existing `em`-based breakpoints (`xs: 22.6em` [360px], `sm: 40em` [640px], `md: 48em` [768px], `lg: 64em` [1024px], `xl: 80em` [1280px], `2xl: 96em` [1536px]) so mobile (`< md`) renders `.phn`-style bottom nav/sheets and desktop (`>= md`) renders `.app` sidebar/dialogs.

---

## 6. Panda CSS Integration Plan (`src/frontend/panda.config.ts`)

1. **Additive Token Extension:** Add `colors.hopro.*` token group and update `semanticTokens.colors.primary` to point to `colors.hopro.primary.*` (`#1f7a3f`) and `semanticTokens.colors.focusRing` to `#7fa8f5`. Keep legacy `primaryDark` / `greyscale` keys available so no existing `suitenumerique/meet` component breaks during incremental migration.
2. **Font Registration:** Define `fonts.sans` starting with `'Be Vietnam Pro'` and `fonts.docSerif` (`'Times New Roman', 'Tinos', serif`), loaded via `@font-face` in `src/frontend/src/styles/fonts.css` from local `src/frontend/src/assets/fonts/`.
3. **Reusable Recipes:** Implement Panda CSS recipes (`hoproButton`, `hoproInput`, `hoproWordHighlight`, `hoproBanner`, `hoproTag`) wrapping `react-aria-components` primitives (`Button`, `TextField`, `Dialog`, `Modal`, `Tabs`, `Menu`, `Popover`, `Switch`) to guarantee keyboard and screen-reader compliance.
4. **CI Guardrail:** Add a lint/test check asserting zero occurrences of `#4e61f6` (`itzone`) and zero external Google Fonts CDN URLs in `src/frontend/src/`.
