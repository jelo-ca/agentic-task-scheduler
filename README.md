# Agentic Task Scheduler

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Gemini 2.0 Flash](https://img.shields.io/badge/Gemini-2.0%20Flash-4285F4?logo=google&logoColor=white)](https://ai.google.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A multiagent personal scheduler that accepts plain-text input, extracts structured task objects using a Gemini-powered pipeline, and answers scheduling questions via a RAG chatbot grounded in your calendar context.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
  - [System Components](#system-components)
  - [Text-to-Task Pipeline](#text-to-task-pipeline)
  - [RAG Chat Flow](#rag-chat-flow)
- [Agent Contracts](#agent-contracts)
- [Project Structure](#project-structure)
- [API Reference](#api-reference)
- [Data Model](#data-model)
- [Few-Shot Specialization](#few-shot-specialization)
- [Evaluation Harness](#evaluation-harness)
- [Configuration](#configuration)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Installation](#installation)
  - [Running the Backend](#running-the-backend)
  - [Running the Evaluation Harness](#running-the-evaluation-harness)
  - [Running the Streamlit UI](#running-the-streamlit-ui)
- [Development Notes](#development-notes)
- [Roadmap](#roadmap)

---

## Overview

The Agentic Task Scheduler converts free-form text like:

> *"Prep slides for the board meeting COB Thursday — critical presentation"*

into a structured, calendar-ready `TaskObject` with resolved temporal fields, inferred priority, and a confidence score — entirely through a chain of Gemini-powered agents.

Key capabilities:

| Capability | Status |
|---|---|
| Plain-text → `TaskObject` via Gemini few-shot parser | ✅ |
| Confidence scoring + clarification prompts | ✅ |
| REST API (FastAPI) for Streamlit frontend integration | ✅ |
| RAG chatbot grounded in task store context | ✅ |
| Few-shot vs baseline evaluation harness | ✅ |
| Google Calendar OAuth sync | 🔜 Phase 6 |
| Streamlit UI | ✅ |

---

## Architecture

```mermaid
graph TD
    User(["Actor: User"])

    subgraph Frontend ["Streamlit Frontend"]
        UI["Task Dashboard + Chat UI"]
    end

    subgraph Backend ["Python Backend"]
        Orchestrator["Orchestrator"]
        Pipeline["Text-to-Task Pipeline"]
        Sync["Calendar Sync Agent"]
        Chat["RAG Chat Agent"]
    end

    GCal[("Google Calendar")]

    User <-->|"input / feedback"| UI
    UI <-->|"tasks + chat"| Orchestrator
    Orchestrator <-->|"parse + normalize"| Pipeline
    Orchestrator -->|"confirmed task"| Sync
    Orchestrator <-->|"question / answer"| Chat
    Sync <--> GCal
    Chat -->|"fetch context"| GCal
```

### System Components

| Layer | Responsibility |
|---|---|
| **Streamlit Frontend** *(planned)* | Task dashboard, natural-language composer, chatbot UI, sync status |
| **FastAPI Backend** | REST gateway; routes all agent work; exposes `/tasks`, `/chat`, `/calendar` |
| **Agent Orchestrator** | Entry point; sequences sub-agents; owns task lifecycle state machine |
| **Text-to-Task Pipeline** | Parser → Temporal → Normalization → Validation |
| **Google Calendar Sync** | Idempotent insert/patch; conflict detection via freebusy query |
| **RAG Chat Agent** | Fetch-and-inject retrieval; grounded generation via Gemini |

### Text-to-Task Pipeline

```mermaid
flowchart TD
    Input((Start))
    Parser["Parser Agent\n(Gemini few-shot)"]
    Temporal["Temporal Agent\n(dateparser)"]
    Normalize["Normalization Agent\n(pure Python)"]
    Validate{{"confidence ≥ 0.75?"}}
    Draft(["TaskObject: draft"])
    Clarify["Return clarification\nprompts to UI"]
    End((End))

    Input -->|"raw text"| Parser
    Parser --> Temporal
    Temporal --> Normalize
    Normalize --> Validate
    Validate -->|"yes"| Draft
    Validate -->|"no"| Clarify
    Clarify -->|"user responds"| Input
    Draft --> End
```

### RAG Chat Flow

At query time, the chat agent:

1. Parses the question for temporal expressions (`dateparser`) to determine a dynamic context window.
2. Fetches all `confirmed` and `synced` tasks within that window from the in-memory store.
3. Serializes tasks as plain-text chunks and ranks them by keyword overlap if more than 20 chunks are present.
4. Injects the ranked context into a grounded Gemini prompt (temperature 0.3) and returns the answer.

No persistent vector store is required for single-user, local operation. The 1 M-token Gemini context window makes fetch-and-inject sufficient.

---

## Agent Contracts

| Agent | Input | Output | Gemini? |
|---|---|---|---|
| **Orchestrator** | `raw_text`, `user_timezone` | `TaskObject`, `pipeline_status`, `clarification_prompts` | No (sequences others) |
| **Parser** | `raw_text` | `title`, `time_expressions`, `duration_hint`, `recurrence_hint`, `priority_hint`, `description_fragments` | Yes — structured JSON extraction, temp=0 |
| **Temporal** | `time_expressions`, `reference_dt`, `user_timezone` | `start_at`, `end_at`, `timezone`, `recurrence_rule` | Fallback only |
| **Normalization** | Parser + Temporal output | Populated `TaskObject` (status=`draft`) | No |
| **Validation** | `TaskObject` | `confidence` (0–1), `clarification_prompts` | No |
| **Calendar Sync** | `TaskObject` (status=`confirmed`) | `calendar_event_id`, `status`, `conflict_events` | No |
| **RAG Chat** | `user_question`, `retrieved_context` | `answer` | Yes — grounded generation, temp=0.3 |

**Confidence scoring rules (Validation Agent):**

| Signal | Score |
|---|---|
| `title` non-empty | +0.20 |
| `time_expressions` non-empty | +0.40 |
| `duration_hint` present | +0.20 |
| `priority_hint` present | +0.20 |

Tasks with confidence ≥ 0.75 proceed to `draft` status; below that threshold the orchestrator returns clarification prompts for the UI to surface.

---

## Project Structure

```
agentic-task-scheduler/
│
├── backend/                        # All server-side logic
│   ├── config.py                   # Centralised env/config loading (python-dotenv)
│   ├── models.py                   # TaskObject, TaskStatus, TaskPriority dataclasses
│   │
│   ├── agents/                     # AI agent implementations
│   │   ├── parser_agent.py         # Gemini parser — baseline (zero-shot) + fewshot modes
│   │   └── orchestrator.py         # Sequences agents; returns TaskObject + pipeline_status
│   │
│   ├── api/                        # FastAPI application
│   │   ├── app.py                  # App factory, CORS, router mounts
│   │   ├── schemas.py              # Pydantic request/response models
│   │   ├── store.py                # In-memory task store (Dict[str, TaskObject])
│   │   └── routes/
│   │       ├── tasks.py            # CRUD + confirm + sync endpoints
│   │       ├── chat.py             # POST /chat → RAG agent
│   │       └── calendar.py         # GET /calendar/freebusy (stub)
│   │
│   └── rag/                        # Retrieval-augmented generation
│       ├── chat_agent.py           # ask() — context injection + Gemini call
│       ├── context_builder.py      # build_context() — chunk assembly + ranking
│       └── temporal_parser.py      # extract_time_range() — dynamic window from question
│
├── eval/                           # Evaluation harness
│   ├── test_cases.py               # 12 predefined inputs with expected field values
│   └── run_eval.py                 # CLI runner — scores baseline vs fewshot, prints delta
│
├── frontend/                       # Presentation layer (CLI demo; Streamlit planned)
│   └── cli.py
│
├── assets/
│   ├── diagrams/                   # Mermaid architecture diagrams
│   └── plan/                       # Living planning docs (task_plan, findings, progress)
│
├── tests/
│   └── test_pawpal.py              # Legacy system test suite (75/76 passing)
│
├── .env.example                    # Environment variable reference
├── requirements.txt
└── main.py                         # CLI entrypoint (runs frontend demo)
```

---

## API Reference

The backend exposes a JSON REST API. Interactive docs are available at [`/docs`](http://localhost:8000/docs) (Swagger UI) and [`/redoc`](http://localhost:8000/redoc) when the server is running.

### Task Endpoints

| Method | Path | Status Codes | Description |
|---|---|---|---|
| `GET` | `/health` | 200 | Liveness check |
| `POST` | `/tasks` | 201 | Submit raw text → Orchestrator → `TaskObject` |
| `GET` | `/tasks` | 200 | List all tasks; optional `?status=draft\|confirmed\|synced` filter |
| `GET` | `/tasks/{id}` | 200, 404 | Fetch a single task |
| `PATCH` | `/tasks/{id}` | 200, 404 | Update `title`, `description`, or clarification responses |
| `DELETE` | `/tasks/{id}` | 204, 404 | Remove a task |
| `POST` | `/tasks/{id}/confirm` | 200, 404, 409 | Transition `draft` → `confirmed` |
| `POST` | `/tasks/{id}/sync` | 200, 404, 409 | Sync `confirmed` task to Google Calendar |

### Chat & Calendar Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/chat` | RAG chatbot — grounded answer from task store context |
| `GET` | `/calendar/freebusy` | Free/busy windows for a time range (`?start=&end=` RFC 3339) |

### Example: Create a Task

```bash
curl -s -X POST http://localhost:8000/tasks \
  -H "Content-Type: application/json" \
  -d '{"raw_text": "Call the client ASAP — blocking the release", "user_timezone": "America/Los_Angeles"}' \
  | python -m json.tool
```

```json
{
  "task": {
    "id": "3f2a1...",
    "title": "Client call",
    "priority": "high",
    "confidence": 0.8,
    "status": "draft",
    "clarification_prompts": []
  },
  "pipeline_status": "draft",
  "clarification_prompts": []
}
```

### Example: Ask the Chat Agent

```bash
curl -s -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "Am I free next Monday?", "user_timezone": "America/Los_Angeles"}' \
  | python -m json.tool
```

---

## Data Model

### `TaskObject`

| Field | Type | Description |
|---|---|---|
| `id` | `str` (UUID) | Stable identifier; also used as Google Calendar event ID (hex, hyphens stripped) |
| `title` | `str` | Event name extracted by Parser Agent |
| `description` | `str` | Joined description fragments |
| `start_at` | `datetime \| None` | Resolved from `time_expressions` by Temporal Agent |
| `end_at` | `datetime \| None` | Resolved end time or inferred from `duration_hint` |
| `timezone` | `str` | IANA timezone name (e.g. `America/Los_Angeles`) |
| `recurrence_rule` | `str \| None` | iCal RRULE string (e.g. `RRULE:FREQ=WEEKLY;BYDAY=MO`) |
| `priority` | `low \| medium \| high` | Inferred by Parser Agent; default `medium` |
| `confidence` | `float \| None` | 0.0–1.0; set by Validation Agent |
| `status` | `draft \| confirmed \| synced \| error` | Task lifecycle state |
| `calendar_event_id` | `str \| None` | Populated by Calendar Sync Agent after insert/patch |

### Task Lifecycle

```
raw_text ──► draft ──► confirmed ──► synced
                  └──► needs_clarification ──► draft (after user responds)
                  └──► error
```

### Google Calendar Field Mapping

| `TaskObject` field | Calendar event field | Notes |
|---|---|---|
| `title` | `summary` | Direct map |
| `start_at` | `start.dateTime` | ISO 8601 → RFC 3339 (formats compatible) |
| `end_at` | `end.dateTime` | Same |
| `timezone` | `start.timeZone` / `end.timeZone` | IANA string |
| `recurrence_rule` | `recurrence[0]` | Wrapped as `"RRULE:<rule>"` |
| `priority`, `tags`, `source_text` | `extendedProperties.private.*` | No native Calendar equivalent |
| `id` (hex) | `id` | Base32hex-valid UUID subset — enables idempotent insert |

---

## Few-Shot Specialization

The parser agent (`backend/agents/parser_agent.py`) ships with two prompt strategies, selectable at runtime:

### `baseline` — Zero-Shot

A minimal prompt with field names and no examples. The model must infer intent, jargon, and format from the instruction alone.

### `fewshot` — Scheduling-Domain Specialization

A prompt pre-seeded with five hand-crafted examples covering the patterns where zero-shot models underperform:

| Pattern | Example | Specialised Behaviour |
|---|---|---|
| Office jargon | "Submit report **EOD** today" | `time_expressions: ["EOD today"]` |
| Urgency → priority | "Review PR **ASAP**, blocking release" | `priority_hint: "high"` |
| Implicit duration | "**Coffee chat** with Sarah at noon" | `duration_hint: "30 minutes"` |
| Standup / 1:1 | "**Quick standup** at 10am" | `duration_hint: "15 minutes"` |
| Casual → low priority | "Catch up with team **sometime next week**" | `priority_hint: "low"` |

The fewshot mode is the production default for `POST /tasks`. The baseline mode is exposed for evaluation comparison.

---

## Evaluation Harness

The harness at `eval/run_eval.py` runs the parser against 12 predefined test cases across three difficulty tiers and scores five metrics per case.

### Metrics

| Metric | Passes when |
|---|---|
| `json_valid` | Output contains at least one non-empty field (not a fallback empty dict) |
| `has_title` | `title` is non-empty and contains ≥1 expected keyword |
| `has_time` | `time_expressions` is non-empty (when a time is expected) |
| `priority_ok` | `priority_hint` matches the expected value |
| `duration_ok` | `duration_hint` is non-null iff expected |

### Test Tiers

| Tier | Cases | Focus |
|---|---|---|
| `simple` | 4 | Explicit date/time; both modes should handle well |
| `medium` | 4 | Office jargon and implicit durations — the specialisation signal |
| `hard` | 4 | Compound or ambiguous expressions |

### Running the Harness

```bash
# Full comparison: baseline vs fewshot across all 12 cases
python eval/run_eval.py

# Target the tier where specialisation is most visible
python eval/run_eval.py --tier medium

# Single mode
python eval/run_eval.py --mode fewshot
python eval/run_eval.py --mode baseline --tier hard
```

### Sample Output

```
════════════════════════════════════════════════════════════════════════
  Agentic Task Scheduler — Parser Evaluation
════════════════════════════════════════════════════════════════════════

────────────────────────────────────────────────────────────────────────
  MODE: FEWSHOT
────────────────────────────────────────────────────────────────────────
  ID             TIER     json_vali has_title has_time  priority_ duration_  TOTAL
  ───────────────────── ───────────────────────────────────────────────────────────
  simple_01      simple     ✓         ✓         ✓         ✓         ✓         5/5
  medium_01      medium     ✓         ✓         ✓         ✓         ✓         5/5
  ...

  Overall: 58/60  [████████████████████░] 96.7%

────────────────────────────────────────────────────────────────────────
  DELTA: fewshot − baseline  (per metric, total across all cases)
────────────────────────────────────────────────────────────────────────
  priority_ok     baseline 8/12  fewshot 11/12  +3 ▲▲▲
  duration_ok     baseline 7/12  fewshot 10/12  +3 ▲▲▲
  has_time        baseline 10/12 fewshot 12/12  +2 ▲▲
  ...
```

---

## Configuration

Copy `.env.example` to `.env` and fill in the required values before starting the server.

```bash
cp .env.example .env
```

| Variable | Required | Description |
|---|---|---|
| `GEMINI_API_KEY` | **Yes** | Google AI Studio API key — used by the Parser Agent and RAG Chat Agent |
| `GEMINI_MODEL` | No | Gemini model ID for parser/chat agents; default: `gemini-2.5-flash` |
| `GEMINI_FALLBACK_MODEL` | No | Retry model used when `GEMINI_MODEL` returns 404/deprecated; default: `gemini-2.5-flash` |
| `GOOGLE_CALENDAR_CLIENT_ID` | No *(Phase 6)* | OAuth 2.0 client ID from Google Cloud Console |
| `GOOGLE_CALENDAR_CLIENT_SECRET` | No *(Phase 6)* | OAuth 2.0 client secret |
| `GOOGLE_CALENDAR_REDIRECT_URI` | No | Default: `http://localhost:8501/oauth2callback` |
| `GOOGLE_CALENDAR_TOKEN_PATH` | No | Path to persisted OAuth token file; default: `.google_token.json` |
| `DEFAULT_TIMEZONE` | No | IANA timezone for task parsing and RAG window; default: `America/Los_Angeles` |
| `DEV_COMPONENT_LOGGING` | No | Enables debug logs for system components (`true`/`false`), default: `false` |

Obtain a Gemini API key at [Google AI Studio](https://aistudio.google.com/app/apikey).

> **Note:** The `backend/config.py` module loads `.env` at import time using `python-dotenv`. Real environment variables take precedence over the `.env` file, so CI/CD environments can inject secrets without a file.

---

## Getting Started

### Prerequisites

- Python 3.10 or later
- A [Gemini API key](https://aistudio.google.com/app/apikey)

### Installation

```bash
# 1. Clone the repository
git clone <repo-url>
cd agentic-task-scheduler

# 2. Create and activate a virtual environment
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows
.venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Open .env and set GEMINI_API_KEY
```

### Running the Backend

```bash
uvicorn backend.api.app:app --reload
```

The server starts at `http://localhost:8000`.

| URL | Description |
|---|---|
| `http://localhost:8000/docs` | Swagger UI — interactive API explorer |
| `http://localhost:8000/redoc` | ReDoc — clean API reference |
| `http://localhost:8000/health` | Liveness check |

### Running the Evaluation Harness

The harness requires `GEMINI_API_KEY` to be set because it calls the Gemini API for each test case.

```bash
# Compare both modes across all 12 test cases
python eval/run_eval.py

# Isolate the tier where few-shot specialisation is most visible
python eval/run_eval.py --tier medium

# Single mode, all tiers
python eval/run_eval.py --mode fewshot
```

Expected runtime: ~30–90 seconds depending on Gemini API latency (24 API calls for a full `--mode both` run).

### Running the Streamlit UI

Start the backend API first:

```bash
uvicorn backend.api.app:app --reload
```

In another terminal, run the frontend:

```bash
streamlit run frontend/streamlit_app.py
```

The Streamlit app opens at `http://localhost:8501` and provides:

- Natural-language task composer (`POST /tasks`)
- Personal schedule board with status and priority badges
- Confirm and sync task actions
- Scheduler chatbot panel (`POST /chat`)

---

## Development Notes

### Running Tests

The legacy test suite covers the underlying scheduler domain logic (75/76 passing; 1 pre-existing failure in a recurring-task edge case unrelated to the agentic pipeline):

```bash
python -m pytest tests/ -q
```

### Task Store

The current store (`backend/api/store.py`) is an in-memory `Dict[str, TaskObject]` — data is lost on server restart. This is intentional for the current phase; persistence (SQLite or a lightweight KV store) is a planned upgrade.

### Adding a New Agent

1. Add the module under `backend/agents/`.
2. Define a typed `run(...)` function that accepts and returns well-typed values.
3. Call it from `backend/agents/orchestrator.py` at the appropriate step.
4. Add test cases to `eval/test_cases.py` if the agent affects parser output.

### Architecture Decision Records

Living planning documents are in `assets/plan/`:

- [`task_plan.md`](assets/plan/task_plan.md) — phased plan, architecture decisions, open questions
- [`findings.md`](assets/plan/findings.md) — API schema analysis, agent contracts, RAG design
- [`progress.md`](assets/plan/progress.md) — session-by-session execution log

Mermaid diagrams covering the full system are in `assets/diagrams/`.

---

## Roadmap

| Phase | Description | Status |
|---|---|---|
| 1 | Baseline and constraints capture | ✅ Complete |
| 2 | Target architecture definition | ✅ Complete |
| 3 | Agent design and contracts | ✅ Complete |
| 4 | Data model and REST API surface | ✅ Complete |
| 5 | RAG pipeline for scheduler chatbot | ✅ Complete |
| 6 | Few-shot parser specialization | ✅ Complete |
| 7 | Evaluation harness | ✅ Complete |
| — | Google Calendar OAuth integration | 🔜 Planned |
| — | Streamlit frontend | ✅ Complete |
| — | Persistent task store | 🔜 Planned |
| — | Conflict detection + resolution UI | 🔜 Planned |

---

*Built with [FastAPI](https://fastapi.tiangolo.com/), [Gemini 2.0 Flash](https://ai.google.dev/), and [python-dateparser](https://dateparser.readthedocs.io/).*
