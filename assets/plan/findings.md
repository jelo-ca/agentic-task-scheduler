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
