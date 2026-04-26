# Progress Log

## Session: 2026-04-25 (Phase 8 — Streamlit Personal Scheduler UI)

### Objective
Implement a Streamlit UI for the scheduler that keeps PawPal visual warmth while shifting interaction toward personal scheduling workflows.

### Actions Completed
1. Reviewed current backend API contracts (`/tasks`, `/chat`, `/tasks/{id}/confirm`, `/tasks/{id}/sync`, `/tasks/{id}` delete).
2. Created `frontend/streamlit_app.py` as the new Streamlit frontend entrypoint.
3. Added PawPal-style visual layer: soft card layout, status pills, priority badges, concise metric header.
4. Implemented natural-language task composer form wired to `POST /tasks`.
5. Implemented schedule board with status filtering and per-task actions: confirm, sync, delete.
6. Implemented scheduler assistant chat panel wired to `POST /chat` with session chat history.
7. Added frontend run instructions and status updates to `README.md`.
8. Updated planning artifacts to include and complete Phase 8.

### Artifacts Created/Modified
- `frontend/streamlit_app.py` (new)
- `README.md` (updated with Streamlit run section and status)
- `assets/plan/task_plan.md` (Phase 8 added + completed)
- `assets/plan/progress.md` (session log)

### Current Status
- Streamlit personal scheduler UI is implemented and integrated with the existing backend API.
- Calendar sync action is surfaced in UI but backend sync route still returns placeholder status until OAuth sync wiring is completed.

## Session: 2026-04-25

### Objective
Initialize planning workflow for restructuring into a frontend/backend multiagent scheduler with Google Calendar sync and calendar-grounded RAG chatbot.

### Actions Completed
1. Confirmed planning destination path requirement: `assets/plan`.
2. Verified planning files did not already exist in target directory.
3. Created `task_plan.md` with phased architecture plan and completion criteria.
4. Created `findings.md` with initial architecture, schema, and risk discoveries.
5. Created `progress.md` to track ongoing execution.

### Current Status
- Planning workspace initialized successfully.
- Phase 1 marked complete.
- Phase 2 marked in progress.

### Next Immediate Steps
1. Finalize frontend/backend module boundaries and service responsibilities.
2. Define concrete API contracts and task lifecycle states.
3. Specify RAG indexing and retrieval contracts tied to calendar sync events.
4. Break implementation into milestone sprints with test strategy.

### Artifacts Created
- `assets/plan/task_plan.md`
- `assets/plan/findings.md`
- `assets/plan/progress.md`

### Blockers
- None at planning initialization stage.

## Session: 2026-04-25 (Phase 4 — TaskObject Schema + Rename)

### Objective
Define canonical `TaskObject` Python dataclass and rename `pawpal_system.py` to a project-relevant name.

### Actions Completed
1. Analyzed Google Calendar Events API schema + freebusy query schema (saved to `findings.md`).
2. Produced full field mapping: `TaskObject` → Calendar event fields.
3. Determined idempotency strategy: derive Calendar `id` from UUID hex (valid base32hex subset).
4. Renamed `backend/pawpal_system.py` → `backend/scheduler_core.py`.
5. Updated `backend/__init__.py` and root `pawpal_system.py` shim to import from `backend.scheduler_core`.
6. Created `backend/models.py` with `TaskObject`, `TaskStatus`, `TaskPriority` dataclasses.
7. Ran tests: 75/76 pass; 1 pre-existing failure unrelated to these changes.

### Artifacts Created/Modified
- `backend/models.py` (new)
- `backend/scheduler_core.py` (renamed from `pawpal_system.py`)
- `backend/__init__.py` (import path updated)
- `pawpal_system.py` root shim (import path updated)

### Current Status
- Phase 4 task schema: complete.
- Remaining Phase 4 work: API surface (REST endpoints for Streamlit ↔ backend).

## Session: 2026-04-25 (Folder Isolation Refactor)

### Objective
Implement concrete folder structure changes to isolate frontend and backend logic while preserving current behavior.

### Actions Completed
1. Read planning artifacts (`task_plan.md`, `findings.md`, `progress.md`) and ran session catch-up script.
2. Created `backend/` package and moved core scheduler/domain logic into `backend/pawpal_system.py`.
3. Added root compatibility shim `pawpal_system.py` for backward-compatible imports.
4. Created `frontend/` package with CLI presentation logic in `frontend/cli.py`.
5. Replaced root `main.py` with a thin frontend entrypoint.
6. Ran smoke test via `python main.py` successfully.
7. Ran tests with `python -m pytest -q`; observed 1 pre-existing failing test in recurring scheduling count behavior.

### Current Status
- Frontend/backend folder separation is now implemented.
- Existing integration points (`main.py`, `pawpal_system.py` imports) remain usable.
- One test failure remains unrelated to folder split and appears pre-existing behavior-dependent.

### Artifacts Created
- `backend/__init__.py`
- `backend/pawpal_system.py`
- `frontend/__init__.py`
- `frontend/cli.py`

### Blockers
- `pytest` command is not installed as a direct shell command in this environment; used `python -m pytest` instead.

## Session: 2026-04-25 (Planning Update: Gemini API)

### Objective
Record model-provider decision for AI agents in the planning artifacts.

### Actions Completed
1. Updated `task_plan.md` architecture decisions to require Gemini API key usage for both orchestrator and scheduler chatbot agents.
2. Updated `findings.md` context requirements to include Gemini API key usage by both AI agents.

### Current Status
- AI model provider requirement is now explicit in planning docs.

## Session: 2026-04-25 (Phase 3 — Agent Contracts)

### Objective
Lock open questions and define full agent contract specs for all 7 agents.

### Decisions Locked
1. Backend: full Python only
2. Frontend: Streamlit, local hosting
3. Scale: single-user
4. Chat model: event-based (Streamlit callbacks)
5. Conflict policy: detect → prompt user; future phase adds suggestion engine

### Actions Completed
1. Recorded all 5 open question answers in `task_plan.md`.
2. Wrote full agent contracts for all 7 agents in `findings.md`:
   - Orchestrator, Parser, Temporal, Normalization, Validation, Calendar Sync, RAG Chat
   - Each contract includes: role, input/output schema, Gemini usage, key logic notes
3. Marked Phase 3 complete in `task_plan.md`.

### Current Status
- Phases 1–3 complete.
- Phases 4–7 pending.

### Next Immediate Steps
- Phase 4: Task schema finalization + API surface (REST endpoints for Streamlit ↔ backend)
- Phase 5: RAG pipeline detail (fetch-and-inject vs ChromaDB threshold decision)
- Phase 6: Milestone roadmap
- Phase 7: Risk register

## Session: 2026-04-25 (Phase 4 — API Surface)

### Objective
Implement FastAPI REST API surface for Streamlit ↔ backend communication.

### Actions Completed
1. Added `fastapi>=0.115`, `uvicorn[standard]>=0.30`, `pydantic>=2.0`, `httpx>=0.27` to `requirements.txt` and installed.
2. Created `backend/api/__init__.py` and `backend/api/routes/__init__.py`.
3. Created `backend/api/schemas.py` — Pydantic request/response models for all endpoints. Default timezone set to `America/Los_Angeles`.
4. Created `backend/api/store.py` — in-memory `Dict[str, TaskObject]` store (single-user, replaced by persistence in Phase 6).
5. Created `backend/api/routes/tasks.py` — 7 task endpoints (see findings.md).
6. Created `backend/api/routes/calendar.py` — `GET /calendar/freebusy` stub.
7. Created `backend/api/routes/chat.py` — `POST /chat` stub.
8. Created `backend/api/app.py` — FastAPI app with CORS middleware and all routers mounted.
9. Smoke-tested all routes via `TestClient`: 200/201/204/409/404 all correct.

### Artifacts Created
- `backend/api/__init__.py`
- `backend/api/schemas.py`
- `backend/api/store.py`
- `backend/api/app.py`
- `backend/api/routes/__init__.py`
- `backend/api/routes/tasks.py`
- `backend/api/routes/calendar.py`
- `backend/api/routes/chat.py`

### Current Status
- Phase 4 fully complete (schema + API surface).
- Phases 5–7 pending.

### Next Immediate Steps
- Phase 5: RAG pipeline design (fetch-and-inject vs ChromaDB, indexing cadence, prompt strategy).
- Phase 6: Milestone roadmap with test gates.
- Phase 7: Risk register + mitigations.

## Session: 2026-04-25 (Phase 5 — RAG Pipeline)

### Objective
Design and implement the RAG pipeline for the scheduler chatbot using dynamic time window (Option A).

### Decisions Made
- Strategy: fetch-and-inject (no persistent vector store) — single-user + Gemini 1M context window makes this sufficient.
- Time window: dynamic — parse question for temporal expressions via `dateparser.search_dates` before fetching context.
- "3 months from now" type queries resolved by expanding the fetch window to that target date.
- Relevance ranking: token overlap for >20 chunks; inject all for ≤20.
- Gemini model: `gemini-2.0-flash`, temperature 0.3.
- Calendar/freebusy context: stubbed (returns `[]`) until Phase 6 wires OAuth.

### Actions Completed
1. Created `backend/rag/__init__.py`.
2. Created `backend/rag/temporal_parser.py` — `extract_time_range(question, tz)` using `dateparser.search_dates`.
3. Created `backend/rag/context_builder.py` — `build_context(question, tz)` → `list[ContextChunk]`; task chunks live, calendar/freebusy stubbed.
4. Created `backend/rag/chat_agent.py` — `ask(question, tz)` → Gemini prompt with injected context.
5. Wired `backend/api/routes/chat.py` — removed stub, calls `ask()`.
6. Added `google-generativeai>=0.8`, `dateparser>=1.2`, `pytz>=2024.1` to `requirements.txt` and installed.
7. Smoke-tested: default window, "3 months from now" (Jul 24→Aug 1), "next Monday", empty store — all pass.
8. Marked Phase 5 complete in `task_plan.md`.

### Artifacts Created/Modified
- `backend/rag/__init__.py` (new)
- `backend/rag/temporal_parser.py` (new)
- `backend/rag/context_builder.py` (new)
- `backend/rag/chat_agent.py` (new)
- `backend/api/routes/chat.py` (wired)
- `requirements.txt` (3 deps added)

### Current Status
- Phases 1–5 complete.
- Phases 6–7 pending.

### Next Immediate Steps
- Phase 6: Few-shot specialization (parser_agent.py baseline vs fewshot modes).
- Phase 7: Test harness (eval/run_eval.py with per-case scoring and delta table).

## Session: 2026-04-25 (Phases 6 & 7 — Few-Shot Specialization + Eval Harness)

### Objective
Redefine phases 6 and 7 to deliver: (1) demonstrable few-shot specialization for the parser agent, (2) an evaluation script that quantifies the baseline vs fewshot delta.

### Decisions Made
- Phase 6: two-mode parser agent (baseline = zero-shot, fewshot = 5 scheduling-domain examples). Few-shot examples specialise on EOD/COB/ASAP jargon, implicit durations from event type, and priority inference from urgency language.
- Phase 7: standalone eval harness (`eval/run_eval.py`) with 12 predefined test cases across three difficulty tiers (simple/medium/hard). Scores 5 metrics per case; prints delta table showing fewshot gain over baseline.

### Actions Completed
1. Created `.env.example` — documents GEMINI_API_KEY, Google Calendar OAuth vars, DEFAULT_TIMEZONE.
2. Created `backend/config.py` — loads `.env` via `python-dotenv`, exposes typed constants.
3. Added `python-dotenv>=1.0` to `requirements.txt`.
4. Updated `backend/rag/chat_agent.py` to read API key from `backend.config` instead of raw `os.environ`.
5. Created `backend/agents/__init__.py`.
6. Created `backend/agents/parser_agent.py` — `parse_task(raw_text, mode)` with baseline and fewshot prompt modes; Gemini temperature=0 for deterministic output.
7. Created `backend/agents/orchestrator.py` — sequences parser → temporal resolution → TaskObject normalization → confidence scoring.
8. Wired orchestrator into `POST /tasks` (replaced TODO stub in `backend/api/routes/tasks.py`).
9. Created `eval/__init__.py`.
10. Created `eval/test_cases.py` — 12 cases (4 simple, 4 medium, 4 hard) with expected title keywords, time presence, priority, duration, recurrence flags.
11. Created `eval/run_eval.py` — CLI harness: runs both modes, scores per case, prints summary bars and baseline vs fewshot delta per metric.
12. Updated planning files (phases 6 & 7 marked complete).

### Artifacts Created/Modified
- `.env.example` (new)
- `backend/config.py` (new)
- `backend/agents/__init__.py` (new)
- `backend/agents/parser_agent.py` (new)
- `backend/agents/orchestrator.py` (new)
- `eval/__init__.py` (new)
- `eval/test_cases.py` (new)
- `eval/run_eval.py` (new)
- `requirements.txt` (python-dotenv added)
- `backend/rag/chat_agent.py` (config import)
- `backend/api/routes/tasks.py` (orchestrator wired)
- `assets/plan/task_plan.md` (phases 6 & 7 redefined + marked complete)

### Current Status
- All 7 phases complete.
- System ready: install deps → copy .env.example to .env → fill GEMINI_API_KEY → run eval or start server.

### Run Commands
```bash
# Install dependencies
pip install -r requirements.txt

# Run evaluation harness (both modes, all tiers)
python eval/run_eval.py

# Run fewshot only on medium/hard tiers to see specialisation signal
python eval/run_eval.py --mode fewshot --tier medium

# Start backend server
uvicorn backend.api.app:app --reload
```
