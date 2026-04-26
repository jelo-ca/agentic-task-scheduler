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
