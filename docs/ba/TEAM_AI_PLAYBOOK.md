# Team AI Playbook — HopRo (BSR05)

- **Project:** HopRo (`hopro-bsr05`)
- **Monorepo:** `greennova` (`src/backend`, `src/frontend`, `src/agents`, `src/summary`, `docs/ba`)
- **Supported AI Coding Agents:** Antigravity (`antigravity`), Codex (`codex`)
- **Team Roster:** `huy` (Tech Lead), `billy` (Fullstack), `fyxh` (Fullstack), `hoang` (AI Engineer)

---

## 1. Local Identity Setup (One-Time per Developer)

1. Copy `.agent/member.local.example.yaml` to `.agent/member.local.yaml` (never commit `member.local.yaml`).
2. Set `member_id` to your exact identifier from `.agent/team.yaml` (`huy`, `billy`, `fyxh`, or `hoang`) and `ai_agent` to `antigravity` or `codex`.
3. Pull the latest `main` branch before starting any task:
   ```bash
   git checkout main && git pull --ff-only origin main
   ```

---

## 2. Core Engineering Guardrails (Non-Negotiable)

1. **Additive-Only Preservation of `suitenumerique/meet` v1.42.0:**
   - Never delete, rename, or break existing `core` models, `/api/v1.0/rooms/...`, `/api/v1.0/recordings/...`, `/external-api/...`, Keycloak OIDC, LiveKit webhooks, E2EE guards, or `src/summary` v2 endpoints.
   - All new backend code lives in `src/backend/hopro/` under `/api/v1.0/hopro/` and `WS /ws/hopro/`.
2. **Pluggable AI/LLM Adapters (`HOPRO_AI_MODE=mock|live`):**
   - `billy` and `fyxh` build against the typed adapter contracts in `mock` mode so MVP flows run end-to-end with zero external model dependencies.
   - `hoang` owns both the `mock` fixtures and the `live` adapter implementations (Silero VAD, Gipformer 1.5, VNTC trigram LM, `Qwen3.5-4B`) wired purely via environment configuration.
3. **Canonical Design Tokens (`hopro.css`):**
   - Use `#1f7a3f` (BSR green), local `'Be Vietnam Pro'` / `'Tinos'` fonts, and `panda.config.ts` tokens. Never import `docs/Tài liệu/design/ds/itzone/tokens.json` (`#4e61f6`).
4. **Privacy & Content-Free Logging:**
   - Never log raw speech, transcript text, pending words, or minutes content. Never grant `Admin` read access to meeting content.

---

## 3. Daily Workflow with `/pick-task`, `/auto-task`, `/audit-task`, and `/safe-git-pr`

### Step 1: Discover & Claim a Task
- **Single task:** Run `/pick-task TASK-E01-002` (or `/pick-task` to pick your next unblocked task from `docs/ba/agent-work/TASKS.md`).
- **Batch orchestration:** Run `/auto-task --dry-run` to preview all unblocked tasks assigned to your `member_id`, or `/auto-task --epic E01` to work through an epic sequentially.
- **Gate A Dependency:** No `Gate: B` implementation task can begin until its Epic's `TASK-E0X-001` (`SPEC-E0X.md`) is explicitly approved in chat by any team member (`huy`, `billy`, `fyxh`, or `hoang` — all developers are equal peers for Gate A review) and recorded in Section 8 of `SPEC-E0X.md`.

### Step 2: Gate A (Spec) & Gate B (Implementation Plan) Approvals
- **For Gate A (any member — `huy`, `billy`, `fyxh`, `hoang`):** Review `docs/ba/specs/SPEC-E0X.md`, verify alignment with `FRD.md` and `ARCHITECTURE_OUTLINE.md`, and reply with explicit approval (e.g., `"Approve SPEC-E01"`).
- **For `billy`, `fyxh`, `hoang` (Gate B):** `/pick-task` reads the approved `SPEC-E0X.md`, `docs/ba/agent-work/tasks/TASK-E0X-YYY.md`, and target source files, then presents an implementation plan for human approval before writing code.

### Step 3: TDD Implementation & Local Quality Gates
- Write tests first mapped to the task's `AC-xxx` criteria.
- Run the affected service gates before committing:
  - Backend: `uv run ruff check .` and `make test-back` (or `bin/pytest`)
  - Frontend: `npm run lint && npm run build && npm test`
  - Agents / Summary: `uv run ruff check . && uv run pytest`
  - Regression baseline: `make test` (must preserve 100% of existing `suitenumerique/meet` tests).
- Commit locally on a feature branch (`feat/task-e0x-yyy-<slug>`). Never commit directly to `main`.

### Step 4: Independent Pre-Publish Audit (`/audit-task`)
- Run `/audit-task TASK-E0X-YYY` against the exact local commit SHA.
- Antigravity runs an independent read-only audit (Claude Sonnet primary; Gemini 4 Neon Medium fallback per global routing rules).
- Fix any P0/P1 blocking findings, re-run affected tests, and re-audit until `TASK_AUDIT_PASS`.

### Step 5: Safe Two-Phase Publishing (`/safe-git-pr`)
- Run `/safe-git-pr` to verify branch safety, commit/push the feature branch, and stop.
- Review the pushed SHA and proposed PR summary, then reply in a **new message** to approve PR creation against `main`.

### Step 6: Epic Integration & Independent Epic Audit
- Once all tasks in an Epic reach `DONE` and merge to `main`, `huy` coordinates the `Gate: C` verification task (`TASK-E0X-005`) and hands off the pinned integration SHA to Codex for independent `/audit-epic`.
