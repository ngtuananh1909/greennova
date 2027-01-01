# Research: FastAPI vs. Flask for AI APIs & AI Meeting Assistant UX

- **Date:** 2027-01-01
- **Task:** `PLAN-FASTAPI-01` (GreenNova / HopRo Django → FastAPI migration)
- **Status:** Complete (stored as artifact during Planning Mode; will be copied to `docs/research/fastapi-vs-flask-and-meeting-ux.md` in Phase 0 after plan approval)

---

## 1. FastAPI vs. Flask for AI / LLM API Communication

### Executive Verdict
**Use FastAPI alone. Do NOT add Flask as a separate AI microservice.**

Adding Flask "to help AI communicate better" provides zero architectural advantage over FastAPI and actively introduces latency, worker contention, duplicate auth/config, and operational overhead. Moreover, GreenNova already runs **FastAPI `0.165.0` + Uvicorn + OpenAI SDK** inside `src/summary/`.

### Technical Comparison

| Dimension | FastAPI (ASGI-Native) | Flask (WSGI-First) |
|---|---|---|
| **Concurrency model** | Native `async def` on Python's `asyncio` event loop via Starlette/ASGI. One worker handles many concurrent slow LLM/ASR requests without blocking. | Synchronous WSGI worker-per-request model. Even Flask 2.0+ `async def` routes spin up an event loop in a thread per request and still occupy the WSGI worker until completion. |
| **Token streaming & SSE** | First-class `StreamingResponse` (and native SSE helpers in newer versions) with `async for chunk in stream:` generators. | Requires a sync generator inside `Response(..., mimetype="text/event-stream")`; Flask's built-in server is strictly sequential, requiring Gunicorn + Gevent (monkey-patching) or migrating to **Quart**. |
| **WebSockets (live transcript)** | Native ASGI WebSocket support (`@app.websocket`). Works cleanly with `redis.asyncio` pub/sub. | Requires external extensions (`Flask-SocketIO` / `simple-websocket`) and special worker configs. |
| **Structured AI outputs** | Native **Pydantic v2** validation directly enforces JSON schemas (e.g., `select`/`keep`/`guess` LLM review outputs) and serializes errors consistently. | Manual validation or third-party libraries (Marshmallow / Pydantic wired manually). |
| **API docs for AI/agent integration** | Automatic OpenAPI 3.1 / Swagger UI (`/docs`) and ReDoc (`/redoc`) from type hints — directly consumable by LLM tool-calling / MCP generators. | Requires extensions (`Flask-RESTX`, `Flask-Smorest`, etc.). |
| **Dependency injection** | Built-in `Depends()` for swapping `HOPRO_AI_MODE=mock|live`, DB sessions, and RBAC guards. | Implicit globals (`flask.g`, `current_app`), less type-safe. |

### When Would Flask Ever Make Sense?
- Only if a team maintains a large legacy synchronous Flask monolith or builds a tiny, low-traffic, strictly synchronous script without streaming/WebSockets.
- **Not applicable here:** GreenNova needs concurrent LLM/vLLM calls (`Qwen3.5-4B`), live transcript WebSockets, SSE token streaming for *"Ask AI"* chat, and strict Pydantic schemas for constrained outputs.

### Key Sources
- FastAPI Official Docs — Streaming & Custom Responses: https://fastapi.tiangolo.com/advanced/custom-response/
- FastAPI Official Docs — Server-Sent Events / Concurrency: https://fastapi.tiangolo.com/
- Flask/Quart Official Docs — Async & Streaming: https://flask.palletsprojects.com/ (via Pallets docs & Gevent/Quart migration guidance)
- Comparative references retrieved via web search (`strapi.io`, `gigagpu.com`, `pynions.com`, `sevalla.com`, `readthedocs.io` Quart docs).

---

## 2. UX Best Practices for Video Conferencing & AI Meeting Assistants

Synthesized from current industry UX patterns (Fellow, DingTalk AI, Harvard AI UX guidance, Orange Loops) and mapped directly onto GreenNova / HopRo.

### 2.1 Onboarding & Trust
1. **Explicit Consent Architecture:** Never record/transcribe silently. Make consent states unmistakable before entering the room and distinguish *audio recording* vs. *transcript storage*.
2. **First-Run Transparency Card:** Plain-language Vietnamese notice covering what is recorded, where audio lives (encrypted Garage S3), retention period (3/7/14 days), and that internal audio is not sent to external public training models.
3. **Sample Meeting / Empty State:** Never drop new users into a blank dashboard. Provide a clear empty state CTA + optionally a pre-seeded sample meeting preview showing how a transcript, review queue, and minutes look.

### 2.2 In-Meeting Experience (Low Cognitive Load)
1. **Single Clean Header & Unobtrusive Controls:** Eliminate dual stacked mobile headers so live video/transcript keeps maximum viewport height.
2. **Universal Recording & AI Status Indicator:** Clear, pulsing badge (`Đang ghi âm · AI đang nhận diện`) vs. paused state (`Đã tạm dừng ghi âm`) with instant confirmation and WS reconnect pill (`Mất kết nối — đang thử lại...`).
3. **Compact, Toggleable Live Transcript:** Collapsible side panel on desktop and bottom drawer on mobile with >=48px tap targets (`NFR-010`).

### 2.3 Post-Meeting Minutes & Review (Action-Oriented Hierarchy)
1. **TL;DR-First Hierarchy:**
   1. One-paragraph **Executive Summary** (`Tóm tắt điều hành`)
   2. **Key Decisions / Conclusions** (`Kết luận cuộc họp`) — bold, scannable bullets
   3. **Action Items** (`Nhiệm vụ & Phân công`) — explicit `@owner` + deadline
   4. Full raw transcript tucked behind a secondary tab / drawer rather than dominating the screen.
2. **Time-Stamped Audio Anchoring:** Every conclusion, marked word, and LLM-review span should link to `start_ms` so one click jumps playback/transcript to that exact moment.
3. **Effortless Inline Human-in-the-Loop Editing:** Clicking an `LLM đoán` span opens inline correction with saving spinner, double-click lock, and auto-scroll to the next unresolved item (never exposing raw `409 UNAPPROVED_LLM_GUESS_REMAINING` codes).
4. **Confidence Cues:** Subtle visual cues (yellow highlight / badge) for low-confidence ASR or speaker attribution so reviewers scan exceptions first.

### 2.4 Conversational "Ask AI" Drawer
- A slide-over drawer powered by **FastAPI SSE streaming** (`/api/v1.0/hopro/meetings/{id}/ask-ai/`) with quick prompt chips tailored for Vietnamese meetings:
  - *"Tóm tắt 3 ý chính cuộc họp"*
  - *"Liệt kê các đầu việc và người phụ trách"*
  - *"Có rủi ro hoặc ý kiến chưa thống nhất nào không?"*
  - *"Soạn email thông báo kết luận cuộc họp"*
- Every AI answer should cite `[MM:SS]` timestamps linking back to source `TranscriptSegment` rows.

### Key Sources
- Fellow AI — Consent & Recording UX: https://fellow.ai/
- Harvard — AI Trust & Hallucination Review Patterns: https://harvard.edu/
- Orange Loops — Probabilistic AI Confidence UI: https://orangeloops.com/
- DingTalk AI — Post-Meeting Scannable Hierarchy: https://dingtalk.io/
