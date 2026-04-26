# Findings: Multiagent Scheduler Planning

## Context Captured
- User requested a project restructure into a multiagent personal scheduler.
- Required capabilities:
  - Parse plain text scheduling input.
  - Agent orchestrator transforms input into structured task objects.
  - Tasks must be displayable in a frontend.
  - Tasks must sync to Google Calendar.
  - Scheduler chatbot should use RAG with context sourced from calendar data.
  - System must be explicitly split into frontend and backend.
  - Both orchestrator and chatbot AI agents should use a Gemini API key.
- Planning files requested under `assets/plan`.

## Current Repo Signals (Initial)
- Existing project appears Python-based at root with files like `app.py` and `main.py`.
- No existing planning markdown files were found in `assets/plan` before setup.

## Proposed Canonical Task Object (Draft)
- `id`: string (uuid)
- `title`: string
- `description`: string
- `start_at`: ISO datetime
- `end_at`: ISO datetime
- `timezone`: IANA string
- `priority`: enum (`low|medium|high`)
- `tags`: string[]
- `source_text`: string (raw user input)
- `confidence`: float (0-1)
- `status`: enum (`draft|confirmed|synced|error`)
- `calendar_event_id`: nullable string
- `created_at` / `updated_at`: ISO datetime

## Multiagent Layout (Draft)
1. **Orchestrator Agent**
   - Routes work and composes final task output.
2. **Parser Agent**
   - Extracts intents/entities from plain text.
3. **Temporal Agent**
   - Resolves dates, times, recurrence, and timezone.
4. **Normalization Agent**
   - Maps extracted data to canonical task schema.
5. **Validation Agent**
   - Detects ambiguity, missing fields, and confidence threshold failures.
6. **Calendar Sync Agent**
   - Creates/updates Google Calendar events with idempotency safeguards.
7. **RAG Chat Agent**
   - Retrieves schedule context and answers planning questions.

## RAG Context Strategy (Draft)
- Source documents:
  - Upcoming events,
  - recently completed tasks,
  - free/busy windows,
  - user scheduling preferences (if available).
- Index refresh:
  - on sync completion,
  - periodic backfill job,
  - manual "refresh context" endpoint.
- Retrieval blend:
  - semantic retrieval over event summaries + metadata filters (date range).

## Phase 3: Agent Contracts (Full Python + Streamlit + Single-User)

### Constraints locked in
- Runtime: Python only, no separate service processes
- UI: Streamlit (event-driven callbacks, no WebSocket)
- Scale: single-user, no auth/multi-tenant concerns
- Conflict policy: detect → prompt user; future phase adds suggestion engine

---

### Agent 1 — Orchestrator
**Role:** Entry point. Sequences sub-agents, owns task lifecycle state machine.

**Input:**
```python
raw_text: str
user_timezone: str  # IANA, e.g. "America/New_York"
```

**Output:**
```python
{
  "task": TaskObject,       # canonical schema (see findings.md)
  "status": "draft" | "needs_clarification" | "error",
  "clarification_prompts": list[str]  # populated when ambiguous
}
```

**Sequence:**
1. Call Parser Agent → entities
2. Call Temporal Agent → resolved datetimes
3. Call Normalization Agent → canonical TaskObject
4. Call Validation Agent → confidence + clarification_prompts
5. If confidence ≥ 0.75 and no required fields missing → return `draft`
6. Else → return `needs_clarification` with prompts for UI to surface

**Gemini call:** Parser and generation steps (steps 1–3 via single LLM call or chained calls).

---

### Agent 2 — Parser Agent
**Role:** Extract intent and entities from raw text via Gemini.

**Input:** `raw_text: str`

**Output:**
```python
{
  "title": str,
  "time_expressions": list[str],   # raw strings like "next Monday at 3pm"
  "duration_hint": str | None,     # e.g. "1 hour"
  "recurrence_hint": str | None,   # e.g. "every week"
  "location": str | None,
  "priority_hint": "low" | "medium" | "high" | None,
  "description_fragments": list[str]
}
```

**Gemini prompt strategy:** structured JSON extraction prompt with few-shot examples. Temperature = 0.

---

### Agent 3 — Temporal Agent
**Role:** Resolve time expressions to absolute ISO datetimes.

**Input:**
```python
time_expressions: list[str]
duration_hint: str | None
recurrence_hint: str | None
reference_dt: datetime   # "now" in user's timezone
user_timezone: str
```

**Output:**
```python
{
  "start_at": str,         # ISO 8601
  "end_at": str,           # ISO 8601
  "timezone": str,         # IANA
  "recurrence_rule": str | None  # iCal RRULE string
}
```

**Implementation note:** Use `dateparser` + `python-dateutil` for resolution; Gemini only as fallback for ambiguous expressions.

---

### Agent 4 — Normalization Agent
**Role:** Merge parser + temporal outputs into canonical TaskObject.

**Input:** Parser output + Temporal output + `raw_text`

**Output:** Fully populated `TaskObject` with `status = "draft"` and `confidence = null` (set by Validation Agent).

**Logic:** pure Python mapping, no LLM call.

---

### Agent 5 — Validation Agent
**Role:** Score confidence, detect missing/ambiguous fields, produce user-facing clarification prompts.

**Input:** `TaskObject`

**Output:**
```python
{
  "task": TaskObject,               # updated with confidence score
  "confidence": float,              # 0.0–1.0
  "clarification_prompts": list[str]
}
```

**Confidence rules (heuristic):**
- `start_at` resolved → +0.4
- `title` non-empty → +0.2
- `end_at` or `duration` present → +0.2
- No time_expressions ambiguous → +0.2

**Threshold:** < 0.75 → surface clarification prompts in Streamlit UI before proceeding.

---

### Agent 6 — Calendar Sync Agent
**Role:** Create/update Google Calendar events; detect conflicts; prompt user on conflict.

**Input:** `TaskObject` (status = "confirmed")

**Output:**
```python
{
  "calendar_event_id": str,
  "status": "synced" | "conflict_detected" | "error",
  "conflict_events": list[CalendarEventSummary]  # populated on conflict
}
```

**Conflict detection flow:**
1. Query Google Calendar `freebusy` for task time window.
2. If busy → return `conflict_detected` + list of conflicting event summaries.
3. Streamlit UI surfaces conflict + prompts user: skip, reschedule, or force-create.
4. On user choice → proceed or abort.

**Idempotency:** check `calendar_event_id` on TaskObject before creating; update if already exists.

---

### Agent 7 — RAG Chat Agent
**Role:** Answer scheduling questions grounded in calendar context.

**Input:**
```python
user_question: str
retrieved_context: list[str]   # injected by retrieval pipeline
```

**Output:** `answer: str`

**Retrieval pipeline (called before agent):**
1. Fetch upcoming events (next 7 days) from Google Calendar API.
2. Fetch free/busy windows.
3. Serialize as plain-text chunks → inject as context into Gemini prompt.

**Index strategy (single-user, local):** no persistent vector store needed initially — fetch-and-inject at query time. Add ChromaDB-backed persistent index in Phase 5 if latency requires it.

**Gemini call:** grounded generation with calendar context blocks + user question. Temperature = 0.3.

---

## Risks Noted Early
- Temporal parsing ambiguity from natural language.
- Calendar API quotas and token expiration handling.
- Duplicate event creation during retries.
- Hallucinated chatbot suggestions without strong retrieval grounding.

## Implementation Findings: Folder Isolation Pass
- Added `backend/` package and moved scheduler/domain system into `backend/pawpal_system.py`.
- Added root compatibility module `pawpal_system.py` that re-exports backend symbols to avoid breaking existing tests/imports.
- Added `frontend/` package and moved CLI/presentation flow into `frontend/cli.py`.
- Simplified `main.py` into a thin entrypoint that runs frontend CLI (`run_cli_demo`).
- Verified the CLI entrypoint still runs successfully with `python main.py`.

## Implementation Findings: Streamlit Personal Scheduler UI (Phase 8)
- Added `frontend/streamlit_app.py` as a dedicated Streamlit frontend, preserving PawPal style cues (friendly theme, card-based rows, status/priority pills) while focusing interactions around personal task scheduling.
- UI is API-driven and currently uses:
  - `POST /tasks` for natural-language task creation,
  - `GET /tasks` for schedule board rendering,
  - `POST /tasks/{id}/confirm` for lifecycle progression,
  - `POST /tasks/{id}/sync` for calendar sync action trigger,
  - `DELETE /tasks/{id}` for removal,
  - `POST /chat` for the scheduler assistant.
- Streamlit layout now mirrors the intended product flow:
  - left column = task composer + schedule board
  - right column = grounded scheduler chat assistant
- Added explicit run instructions in `README.md` for two-terminal startup:
  1. `uvicorn backend.api.app:app --reload`
  2. `streamlit run frontend/streamlit_app.py`
- Current known limitation remains backend-side: sync action can be invoked in UI but returns non-final status until Google Calendar OAuth wiring is implemented.

---

## Phase 4: Google Calendar API Schema Analysis

### Minimum Required Fields for `events.insert`

Only two fields are strictly required:

- `start` → `{ dateTime: RFC3339, timeZone: IANA }` (or `date: yyyy-mm-dd` for all-day)
- `end` → same structure

### Practically Necessary Fields (not required but needed for quality events)

| Field | Type | Notes |
| --- | --- | --- |
| `summary` | string | Event title — maps from our `title` |
| `description` | string | Supports HTML |
| `recurrence[]` | list[string] | iCal RRULE strings (e.g. `"RRULE:FREQ=WEEKLY"`) |
| `reminders` | object | `useDefault: true` or `overrides[]` with `method`+`minutes` |
| `id` | string | Base32hex, 5–1024 chars; set ourselves for idempotency |
| `extendedProperties.private` | dict | Store our internal fields here (see mapping below) |

### Field Mapping: TaskObject → Google Calendar Event

| TaskObject field | Calendar field | Notes |
| --- | --- | --- |
| `id` | `extendedProperties.private.task_id` + calendar `id` | Derive calendar `id` from our UUID (base32hex-stripped) |
| `title` | `summary` | Direct map |
| `description` | `description` | Direct map |
| `start_at` (ISO 8601) | `start.dateTime` (RFC3339) | Formats compatible; ensure offset present |
| `end_at` (ISO 8601) | `end.dateTime` (RFC3339) | Same |
| `timezone` | `start.timeZone` + `end.timeZone` | IANA string — same format |
| `recurrence_rule` | `recurrence[0]` | Wrap as `"RRULE:<rule>"` string |
| `priority` | `extendedProperties.private.priority` | No native Calendar equivalent |
| `tags` | `extendedProperties.private.tags` | JSON-serialized list |
| `source_text` | `extendedProperties.private.source_text` | Raw user input |
| `confidence` | `extendedProperties.private.confidence` | Float as string |
| `status` | `extendedProperties.private.status` | Internal lifecycle state |
| `calendar_event_id` | `id` (returned by API) | Stored back on TaskObject after sync |
| `created_at` | `created` (read-only from API) | Use API value on sync |
| `updated_at` | `updated` (read-only from API) | Use API value on sync |

### Idempotency Strategy

- Derive Calendar `id` from our UUID: strip hyphens → lowercase base32hex-compatible string (UUIDs use hex chars only — valid subset of base32hex).
- Before insert: attempt `events.get(calendarId, eventId)` — if 200 → patch; if 404 → insert.
- Avoids duplicate creation on retry without needing a separate lookup field.

### Freebusy Query (Conflict Detection)

**Endpoint:** `POST /calendar/v3/freeBusy`

**Required request fields:**

```json
{
  "timeMin": "<RFC3339>",
  "timeMax": "<RFC3339>",
  "items": [{ "id": "primary" }]
}
```

**Response structure:**

```json
{
  "calendars": {
    "primary": {
      "busy": [
        { "start": "<RFC3339>", "end": "<RFC3339>" }
      ]
    }
  }
}
```

**Usage:** before inserting, query freebusy for task's `[start_at, end_at]` window. If `busy[]` non-empty → surface conflict to user.

### Key Constraints Noted

- `extendedProperties.private` keys are per-calendar (not shared with attendees) — correct for single-user.
- `recurrence[]` entries must be valid RFC5545 RRULE/EXRULE/RDATE/EXDATE strings.
- `id` field: if set by us, must be 5–1024 chars, base32hex (`[0-9a-v]`). UUID hex (0-9a-f) is a valid subset.
- Max 5 reminder overrides per event.
- `updated` timestamp does NOT change when reminders change — don't rely on it as a sync signal for reminder edits.

---

## Phase 5: RAG Pipeline — Fetch-and-Inject (Dynamic Window)

### Strategy
No persistent vector store. Single-user + local + Gemini 1M token context window = fetch-and-inject is sufficient.

### Dynamic Time Window (Option A)
Before fetching context, parse the question for temporal expressions via `dateparser.search.search_dates`.
- Single date found → window: `[date - 1 day, date + 7 days]`
- Date range found → window: `[earliest - 1 day, latest + 1 day]`
- No temporal expression → window: `[now, now + 7 days]` (default)

This means "3 months from now" or "next Tuesday" or "May to June" all resolve to the correct fetch window automatically.

### Context Sources
| Source | Phase 5 | Phase 6 |
| --- | --- | --- |
| TaskObject store (confirmed/synced) | live | live |
| Google Calendar events | stubbed → `[]` | wired |
| Free/busy windows | stubbed → `[]` | wired |

### ContextChunk Schema
```python
@dataclass
class ContextChunk:
    text: str        # serialized plain text
    source: str      # "task" | "calendar" | "freebusy"
    source_id: str   # task UUID or calendar event ID
```

### Serialization Format
```
[TASK] Doctor appointment | Mon Apr 27 2026 10:00 AM PDT–11:00 AM | priority: high | status: confirmed
[TASK] Team standup | Tue Apr 28 2026 09:00 AM PDT–09:30 AM | priority: medium | status: synced | recurs: RRULE:FREQ=WEEKLY
```

### Relevance Ranking
- ≤20 chunks → inject all
- >20 chunks → score by token overlap with question (no embeddings), keep top 20

### Gemini Prompt Structure
```
System + grounding instruction
Today: {date} ({timezone})

=== SCHEDULE CONTEXT ===
{chunks joined by \n}

=== QUESTION ===
{user_question}
```

### Gemini Config
- Model: `gemini-2.0-flash`
- Temperature: 0.3
- API key: `GEMINI_API_KEY` env var

### Module Layout
```
backend/rag/
  __init__.py
  temporal_parser.py   — extract_time_range(question, tz) → (start, end)
  context_builder.py   — build_context(...) → list[ContextChunk]
  chat_agent.py        — ask(question, tz) → (answer, context_used)
```

### New Dependencies
- `google-generativeai>=0.8`
- `dateparser>=1.2`
- `pytz>=2024.1`

### Smoke Test Results (2026-04-25)
- `"what is on my schedule?"` → default window ✓
- `"what do I have 3 months from now?"` → Jul 24 → Aug 1 window ✓
- `"am I free next Monday?"` → Apr 26 → May 4 window ✓
- `build_context` on empty store → 0 chunks ✓

---

### Fields to Drop from TaskObject (redundant with Calendar)

- No fields need to be dropped — Calendar `created`/`updated` supplement ours but we keep our own for pre-sync state tracking.

---

## Phase 4: REST API Surface

### Endpoint Inventory

| Method | Path | Status | Description |
| --- | --- | --- | --- |
| GET | `/health` | 200 | Liveness check |
| POST | `/tasks` | 201 | Submit raw text → Orchestrator → TaskObject (stub) |
| GET | `/tasks` | 200 | List all tasks; optional `?status=` filter |
| GET | `/tasks/{id}` | 200/404 | Fetch single task |
| PATCH | `/tasks/{id}` | 200/404 | Update title, description, or clarification responses |
| DELETE | `/tasks/{id}` | 204/404 | Remove task from store |
| POST | `/tasks/{id}/confirm` | 200/404/409 | Transition draft → confirmed |
| POST | `/tasks/{id}/sync` | 200/404/409 | Sync confirmed task to Google Calendar (stub) |
| GET | `/calendar/freebusy` | 200 | Query free/busy windows; `?start=&end=` RFC3339 (stub) |
| POST | `/chat` | 200 | RAG chatbot query (stub) |

### Key Design Decisions

- **In-memory store** (`backend/api/store.py`): simple `Dict[str, TaskObject]`; replaced with persistence in Phase 6.
- **Default timezone**: `America/Los_Angeles` on all request schemas.
- **Stub pattern**: agent-wired endpoints return valid schema with `pipeline_status="draft"` or `status="error"` until Phase 5 wires real agents.
- **CORS**: `allow_origins=["*"]` — acceptable for local Streamlit only.
- **Interactive docs**: available at `/docs` (Swagger UI) and `/redoc` via FastAPI defaults.

### File Layout

```
backend/api/
  __init__.py
  app.py          — FastAPI app, CORS, router mounts
  schemas.py      — Pydantic request/response models
  store.py        — in-memory TaskObject store
  routes/
    __init__.py
    tasks.py      — 7 task endpoints + _to_response helper
    calendar.py   — GET /calendar/freebusy
    chat.py       — POST /chat
```

### Smoke Test Results (2026-04-25)

All 10 route behaviors verified via `fastapi.testclient.TestClient`:
- health 200, create 201, list count correct, get 200, confirm 200, double-confirm 409, freebusy 200, chat 200, delete 204, get-after-delete 404.
