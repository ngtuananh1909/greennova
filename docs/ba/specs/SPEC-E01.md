# SPEC-E01 — Dual Authentication, Account Governance & RBAC

| Metadata | Details |
|---|---|
| **Spec ID** | SPEC-E01 |
| **Epic** | E01 — Dual Authentication, Account Governance & RBAC |
| **Domain Lead** | huy |
| **Current Assignee** | huy |
| **Status** | APPROVED |
| **Dependencies** | None |
| **Linked Requirements** | BR-001, BR-002, BR-003, BR-004, BR-005, BR-024, FR-001, FR-002, FR-003, FR-004, FR-005, NFR-003, NFR-006, NFR-008, NFR-010, NFR-011, NFR-012, NFR-016 |
| **Linked Tasks** | TASK-E01-001, TASK-E01-002, TASK-E01-003, TASK-E01-004, TASK-E01-005 |
| **Linked Acceptance Criteria** | AC-001, AC-002, AC-003, AC-004, AC-005, AC-006, AC-007, AC-008, AC-009, AC-010 |

---

## 1. Problem and Scope

### Problem Statement
BSR employees need to authenticate into HopRo using either existing Keycloak OIDC SSO or an internal Employee ID (`Mã nhân viên`) + password, enforce brute-force lockout and first-login password change policies, and operate under a strict 4-role least-privilege RBAC model (`Participant`, `Secretary`, `Chair`, `Admin`) where `Admin` has zero automatic read access to meeting transcripts, audio, pending words, or minutes—without breaking any existing `suitenumerique/meet` v1.42.0 functionality.

### In Scope
1. Scaffold additive Django app `src/backend/hopro/` mounted under `/api/v1.0/hopro/`.
2. Preserve Keycloak OIDC (`mozilla-django-oidc` / `lasuite.oidc_login`) and auto-provision `HoproUserProfile` with default `role='participant'`.
3. Add Employee ID + password login (`/api/v1.0/hopro/auth/login/`) with 5-attempt / 15-minute lockout (`423 Locked`), forced first-login password change (`≥8 chars`, lowercase, `≥1 digit`), and logout.
4. Implement 4-role RBAC permission classes (`IsHoproAdmin`, `IsMeetingCreatorRole`, `IsMeetingSecretary`, `IsMeetingChair`, `HasMeetingContentAccess` with `ADMIN_CONTENT_ISOLATION`).
5. Implement Admin Account CRUD (`GET/POST/PATCH /api/v1.0/hopro/admin/accounts/`) with one-time temporary password generation, lock/unlock, and user font-scale preference (`1.0 / 1.2 / 1.35`).
6. Build responsive frontend pages: `PAGE-001` (`/login`), `PAGE-002` (`/change-password`), `PAGE-003` (`/account`), `PAGE-024` (`/admin/accounts`), and role-based route guards.

### Out of Scope
1. Voice enrollment and personal voice profile (`SPEC-E02`).
2. Meeting creation, LiveKit room controls, and minutes workflows (`SPEC-E03..SPEC-E07`).
3. Self-service password reset via email/SMS (BSR policy routes forgot-password to Admin).

### Assumptions & Risks
- **A1**: Employee ID login shares the same Django session backend as `suitenumerique/meet` so existing `/api/v1.0/rooms/` and LiveKit token APIs work seamlessly.
- **Risk 1**: Modifying `core.User` directly could break upstream `suitenumerique/meet` migrations or OIDC serializers. *Mitigation*: Use a strictly additive 1:1 `HoproUserProfile` model in `src/backend/hopro/models.py` with zero destructive changes to `core`.

---

## 2. Repositories and Technical Baseline

| Repository | Baseline Status & Key Modules |
|---|---|
| `backend` (`src/backend`) | Preserves `core/` (`User`, OIDC, rooms, recordings). Adds `src/backend/hopro/` (`models.py`, `permissions.py`, `middleware.py`, `views/auth.py`, `views/admin_accounts.py`, `serializers/`, `urls.py`, `migrations/`). Registers `hopro` in `meet/settings.py` and `meet/urls.py`. |
| `frontend` (`src/frontend`) | Preserves existing OIDC login flow. Adds `src/frontend/src/features/hopro/auth/` (`LoginPage`, `ChangePasswordPage`, `AccountPage`, `AdminAccountsPage`, `RoleGuard`) using `panda.config.ts` HopRo tokens. |
| `docs` (`docs/ba`) | `PRD.md`, `FRD.md`, `ARCHITECTURE_OUTLINE.md`, `MODULES_AND_PAGES.md`, `DESIGN.md`, `SPEC-E01.md`. |

---

## 3. Architecture and Invariant Boundaries

- **Additive-Only Preservation (BR-001)**: Existing `/api/v1.0/authenticate/`, `/api/v1.0/callback/`, `/api/v1.0/rooms/`, `/api/v1.0/recordings/`, and `/external-api/` remain unaltered in contract.
- **Lockout State & Idempotency**: Failed login counters are tracked atomically in Redis (`hopro:lockout:{employee_id}`) and mirrored on `HoproUserProfile.failed_login_count` / `locked_until`. The 5th consecutive failure sets `locked_until = now + 15m` and returns `423 ACCOUNT_LOCKED`. Admin unlock clears both DB and Redis keys immediately.
- **Forced Password Change Gate**: `ForcePasswordChangeMiddleware` intercepts every `/api/v1.0/hopro/*` request (except `/auth/change-password/` and `/auth/logout/`) for users with `must_change_password=True` and returns `403 PASSWORD_CHANGE_REQUIRED`.
- **Admin Content Isolation**: `HasMeetingContentAccess` explicitly rejects `role == 'admin'` with `403 ADMIN_CONTENT_ISOLATION` unless the admin user is explicitly registered in `nguoi_tham_du` for that meeting.

---

## 4. Detailed Specification

### 4.1 Data Models & Schemas
- `HoproUserProfile` (`hopro_nguoi_dung`):
  - `user`: `OneToOneField(core.User, on_delete=CASCADE, related_name='hopro_profile')`
  - `employee_id`: `CharField(max_length=64, unique=True, null=True, blank=True)`
  - `department`: `CharField(max_length=128, blank=True)`
  - `role`: `CharField(choices=['participant', 'secretary', 'chair', 'admin'], default='participant')`
  - `font_scale`: `CharField(choices=['1.0', '1.2', '1.35'], default='1.0')`
  - `must_change_password`: `BooleanField(default=False)`
  - `failed_login_count`: `PositiveSmallIntegerField(default=0)`
  - `locked_until`: `DateTimeField(null=True, blank=True)`
  - `is_locked_by_admin`: `BooleanField(default=False)`
  - `auth_source`: `CharField(choices=['oidc', 'employee_id'], default='employee_id')`

### 4.2 API Contracts & Error Envelopes
- Error envelope (all `/api/v1.0/hopro/*` endpoints): `{"error": {"code": "...", "message": "...", "details": {}}}`.
- `POST /api/v1.0/hopro/auth/login/`: `{employee_id, password}` → `200 {user, role, must_change_password, font_scale}` | `400`, `401 INVALID_CREDENTIALS`, `423 ACCOUNT_LOCKED {locked_until, remaining_seconds}`.
- `POST /api/v1.0/hopro/auth/change-password/`: `{current_password, new_password}` → `200 {must_change_password: false}` | `400 WEAK_PASSWORD`.
- `POST /api/v1.0/hopro/auth/logout/`: `{}` → `204 No Content`.
- `PATCH /api/v1.0/hopro/me/preferences/`: `{font_scale: "1.0"|"1.2"|"1.35"}` → `200 {font_scale}`.
- `GET/POST/PATCH /api/v1.0/hopro/admin/accounts/`: Admin-only (`IsHoproAdmin`). `POST` returns `{id, employee_id, role, must_change_password: true, temp_password}` once; `PATCH` supports role/department updates and lock/unlock.

### 4.3 UI States & Accessibility
- Pages: `PAGE-001` (`Main`, `A2–A11`), `PAGE-002` (`A8`), `PAGE-003` (`B3–B6`), `PAGE-024` (`G8–G12`).
- States: Loading (spinner/skeleton), Empty (field hints, zero search results), Error (invalid credentials, 15m lockout countdown, weak password rules, duplicate employee ID), Permission Denied (role-home redirect).
- Tokens: `hopro.css` mapped in `panda.config.ts` (`#1f7a3f`, `'Be Vietnam Pro'`, 48px inputs/buttons, 3px `#7fa8f5` focus ring, WCAG AA contrast).

### 4.4 AI / RAG Pipeline
- N/A for E01 (no AI inference calls).

---

## 5. Security, Privacy & KB Impact Controls

- Password hashing uses Django Argon2/PBKDF2; temporary passwords are generated via `secrets.token_urlsafe` and never logged.
- Rate limiting on `/api/v1.0/hopro/auth/login/` protects against credential stuffing.
- Structured content-free audit events emitted for login success/failure, lockout, Admin account creation, role change, and lock/unlock (`NFR-016`).

```text
KB Impact: NONE
Affected KB IDs/files: none
Reason: Greennova monorepo uses docs/ba as the authoritative BA specification root.
Evidence required: Unit/integration tests for AC-001..AC-010 and full make test regression pass.
```

---

## 6. Testing Strategy & Quality Gates

- Unit & API tests in `src/backend/hopro/tests/test_auth_rbac.py` covering `AC-001..AC-010`.
- Frontend component & route-guard tests in `src/frontend/src/features/hopro/auth/__tests__/`.
- Commands:
  - Backend: `uv run ruff check .` and `make test-back` (or `bin/pytest hopro core`)
  - Frontend: `npm run lint && npm run build && npm test`

---

## 7. Migration & Rollback Strategy

- Forward: `python manage.py migrate hopro` creates additive `hopro_nguoi_dung` table only; existing `core_user` rows remain untouched and auto-provision `HoproUserProfile` on login or via management command.
- Rollback: `python manage.py migrate hopro zero` drops `hopro_*` tables with zero impact on `core_*` tables or OIDC authentication.

---

## 8. Specification Approval Record (Mandatory Gate)

> **GATE RULE**: Code modification for this epic CANNOT begin until any team member (`billy`, `fyxh`, `hoang`, or `huy` — equal peers for Gate A review) explicitly approves this specification in chat.

```yaml
approval_record:
  spec_id: SPEC-E01
  approver_member_id: billy
  approver_role: Fullstack
  approval_timestamp: 2026-12-29T06:56:09Z
  spec_content_sha256: 76601c269d5aca6b16fa0ea1ff5d43e6804759b84aef8bb224c1d9cada6711e0
  approval_chat_message: "Duyệt batch Gate A SPEC-E01..E08 + Gate B FE/BE 18 tasks + deps"
  status: APPROVED
```
