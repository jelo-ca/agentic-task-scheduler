# Agentic Task Scheduler

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Gemini 2.0 Flash](https://img.shields.io/badge/Gemini-2.0%20Flash-4285F4?logo=google&logoColor=white)](https://ai.google.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A multiagent personal scheduler that accepts plain-text input, extracts structured task objects using a Gemini-powered pipeline, and answers scheduling questions via a RAG chatbot grounded in your calendar context.

## Video demo (Loom)

[**VIDEO LINK**](https://www.loom.com/share/f8adc1f300a14fc4b587bdfeeac637c4)

---

## Table of Contents

### CodePath Requirements

- [Original Project Context](#original-project-context)
- [Title and Summary](#title-and-summary)
- [Video demo (Loom)](#video-demo-loom)
- [Architecture Overview](#architecture-overview)
- [Setup Instructions](#setup-instructions)
- [Sample Interactions](#sample-interactions)
- [Design Decisions](#design-decisions)
- [Testing Summary](#testing-summary)
- [Reflection](#reflection)

### Project Details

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

## Original Project Context

The original project is from Module 2's **PawPal+**. PawPal+ was built to help pet owners capture, organize, and manage pet-care tasks such as feeding, vet visits, medication, and recurring routines. It introduced the core scheduling model (`pawpal_system.py`), conflict-aware task handling, and a friendly interface pattern that this project extends into a general-purpose AI task scheduler.

## Title and Summary

**PlanPal** is an AI-assisted scheduling system that converts natural-language requests into structured tasks, helps users confirm and manage those tasks, and answers schedule questions with grounded context. It matters because most people think in plain language, when someone wants to schedule a dinner tomorrow, they need to adjust the fields in their calendar app costing minutes that stack up throughout the day; this project reduces friction between intention and execution by turning messy input into reliable, actionable plans automatically inputting events into a calendar.

## Architecture Overview

Canonical architecture diagrams are versioned as Mermaid sources under [`assets/diagrams/`](assets/diagrams/). The blocks below are embedded from the approved files so the README stays aligned with those sources; update the `.mmd` files when the architecture changes.

### System overview — [`01_system_overview.mmd`](assets/diagrams/01_system_overview.mmd)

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

### Text-to-task pipeline — [`02_text_to_task_pipeline.mmd`](assets/diagrams/02_text_to_task_pipeline.mmd)

```mermaid
flowchart TD
    Input((Start))
    Parser["Parser Agent"]
    Temporal["Temporal Agent"]
    Normalize["Normalization Agent"]
    Validate{{"confidence >= 0.75?"}}
    Draft(["TaskObject: draft"])
    Clarify["Return clarification prompts to UI"]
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

Together, these diagrams show UI/API boundaries, a single orchestration entry point, and the parsing pipeline with a confidence gate and clarification loop—matching the deeper sections later in this README.

## Setup Instructions

1. Clone the repository and enter the project directory.
2. Create and activate a Python virtual environment.
3. Install dependencies from `requirements.txt`.
4. Copy `.env.example` to `.env` and set `GEMINI_API_KEY`.
5. Start the backend server with `uvicorn backend.api.app:app --reload`.
6. In a second terminal, launch the UI with `streamlit run frontend/streamlit_app.py`.
7. Open `http://localhost:8501` for the app and `http://localhost:8000/docs` for API docs.

## Sample Interactions

### Example 1: Plain-Text Task Creation

**Input:**  
`"Prep slides for the board meeting COB Thursday — critical presentation"`

**AI Output (simplified):**

```json
{
  "task": {
    "title": "Prepare board meeting slides",
    "priority": "high",
    "time_expressions": ["COB Thursday"],
    "confidence": 0.8,
    "status": "draft"
  },
  "pipeline_status": "draft",
  "clarification_prompts": []
}
```

### Example 2: Clarification Flow

**Input:**  
`"Schedule a check-in with Alex soon"`

**AI Output (simplified):**

```json
{
  "task": {
    "title": "Check-in with Alex",
    "priority": "medium",
    "confidence": 0.4,
    "status": "draft"
  },
  "pipeline_status": "needs_clarification",
  "clarification_prompts": [
    "What day and time should this happen?",
    "How long should the check-in be?"
  ]
}
```

### Example 3: Schedule Q&A via RAG

**Input:**  
`"Am I free next Monday afternoon?"`

**AI Output (simplified):**

```json
{
  "answer": "You are free from 1:00 PM to 3:30 PM, then you have a confirmed design review at 4:00 PM.",
  "window_start": "2026-04-27T12:00:00-07:00",
  "window_end": "2026-04-27T18:00:00-07:00"
}
```

## Design Decisions

- We kept the original PawPal scheduling core and extended it instead of replacing it, preserving continuity with project's work.
- FastAPI + Streamlit was chosen for fast iteration: clean API boundaries in the backend with a lightweight interactive frontend. This was so I can extend the frontend into React after the course.
- The parser uses Gemini with few-shot examples because domain-specific prompting improved handling of shorthand like "EOD" and "ASAP".
- The RAG assistant uses fetch-and-inject over local task data instead of a vector database; this reduces complexity for a single-user local deployment.
- Trade-off: in-memory task storage keeps development simple but does not survive restarts; persistence is planned as a next step, most likely Postgres or Google Calendar as a "database"

## Testing Summary

What worked well:
- The parser evaluation harness showed strong gains from few-shot prompting, especially on medium/hard ambiguity cases.
- End-to-end API flows (`/tasks`, confirm/sync transitions, `/chat`) worked consistently in local runs.

What did not work perfectly:
- One legacy recurring-task edge case remains in the historical test suite (pre-existing issue).
- Temporal ambiguity still requires clarification prompts for underspecified inputs.

What we learned:
- Prompt design can produce measurable gains, but deterministic validation and fallback logic are required for reliability.
- Clear lifecycle states (`draft`, `confirmed`, `synced`) make debugging and user trust much better.

## Reflection

This project reinforced that AI systems are strongest when language models are treated as one component inside a structured pipeline, not as a single all-in-one solution. The most important problem-solving pattern was combining probabilistic extraction with deterministic checks, typed contracts, and user clarification loops. Building from PawPal+ into a broader scheduler also showed how thoughtful architecture reuse can accelerate development while still enabling substantial capability growth.

**End of CodePath**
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
| Baseline vs few-shot evaluation harness (12 cases, 5 metrics) | ✅ |
| Adversarial robustness eval (8 holdout × 5 transforms, CI) | ✅ |
| Context sensitivity & regression eval (2 experiments, F1) | ✅ |
| AI Insights tab — pipeline explainability + guardrails + live graphs | ✅ |
| Google Calendar OAuth sync | 🔜 Planned |
| Streamlit UI | ✅ |

---

## Architecture

Approved diagram sources: [`01_system_overview.mmd`](assets/diagrams/01_system_overview.mmd), [`02_text_to_task_pipeline.mmd`](assets/diagrams/02_text_to_task_pipeline.mmd), [`03_calendar_sync_flow.mmd`](assets/diagrams/03_calendar_sync_flow.mmd), [`04_rag_chat_flow.mmd`](assets/diagrams/04_rag_chat_flow.mmd), [`05_task_lifecycle.mmd`](assets/diagrams/05_task_lifecycle.mmd), [`06_data_model.mmd`](assets/diagrams/06_data_model.mmd).

### System overview — [`01_system_overview.mmd`](assets/diagrams/01_system_overview.mmd)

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

### Text-to-Task Pipeline — [`02_text_to_task_pipeline.mmd`](assets/diagrams/02_text_to_task_pipeline.mmd)

```mermaid
flowchart TD
    Input((Start))
    Parser["Parser Agent"]
    Temporal["Temporal Agent"]
    Normalize["Normalization Agent"]
    Validate{{"confidence >= 0.75?"}}
    Draft(["TaskObject: draft"])
    Clarify["Return clarification prompts to UI"]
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

*(Implementation detail: the Parser Agent uses Gemini few-shot extraction; the Temporal Agent resolves expressions with `dateparser` where applicable.)*

### Calendar sync flow — [`03_calendar_sync_flow.mmd`](assets/diagrams/03_calendar_sync_flow.mmd)

```mermaid
flowchart TD
    Start((Start))
    Check{{"Event already synced?"}}
    Freebusy["Query Google Calendar freebusy"]
    Conflict{{"Conflict detected?"}}
    Prompt["Prompt User: skip / reschedule / force"]
    Create["Create or Update Calendar Event"]
    Done((Synced))
    Abort((Skipped))

    Start --> Check
    Check -->|"yes"| Create
    Check -->|"no"| Freebusy
    Freebusy --> Conflict
    Conflict -->|"no"| Create
    Conflict -->|"yes"| Prompt
    Prompt -->|"force or reschedule"| Create
    Prompt -->|"skip"| Abort
    Create --> Done
```

### RAG Chat Flow — [`04_rag_chat_flow.mmd`](assets/diagrams/04_rag_chat_flow.mmd)

At query time, the chat agent:

1. Parses the question for temporal expressions (`dateparser`) to determine a dynamic context window.
2. Fetches all `confirmed` and `synced` tasks within that window from the in-memory store.
3. Serializes tasks as plain-text chunks and ranks them by keyword overlap if more than 20 chunks are present.
4. Injects the ranked context into a grounded Gemini prompt (temperature 0.3) and returns the answer.

No persistent vector store is required for single-user, local operation. The 1 M-token Gemini context window makes fetch-and-inject sufficient.

```mermaid
flowchart TD
    User(["User"])
    Route["POST /chat\nchat route"]
    Agent["chat_agent.ask()\nquestion · user_timezone"]

    User -->|"question + timezone"| Route
    Route --> Agent

    subgraph TW["Time Window Resolution  (temporal_parser.py)"]
        TP["extract_time_range(question, tz)"]
        DS{"temporal expression\nin question?"}
        EW["expand window\naround target date\ne.g. 3 months from now → Jul 24–Aug 1"]
        DW["default window\nnow → now + 7 days"]
        WIN[/"(start, end)"/]

        TP --> DS
        DS -->|"yes"| EW
        DS -->|"no"| DW
        EW --> WIN
        DW --> WIN
    end

    subgraph CB["Context Builder  (context_builder.py)"]
        T1["task chunks\nconfirmed / synced TaskObjects in window"]
        T2["calendar chunks\n⚠ Phase 6 — Google Calendar API stub"]
        T3["freebusy chunks\n⚠ Phase 6 — freebusy query stub"]
        MERGE["merge all chunks"]
        RANK{"> 20 chunks?"}
        TOP["rank by token overlap\nkeep top 20"]
        ALL["inject all"]
        CTX[/"list[ContextChunk]\ntext · source · source_id"/]

        T1 --> MERGE
        T2 --> MERGE
        T3 --> MERGE
        MERGE --> RANK
        RANK -->|"yes"| TOP
        RANK -->|"no"| ALL
        TOP --> CTX
        ALL --> CTX
    end

    subgraph GEN["Grounded Generation  (chat_agent.py)"]
        PROMPT["assemble prompt\nSystem + Today + Context + Question"]
        GEMINI["Gemini 2.0 Flash\ntemperature = 0.3"]
        OUT[/"answer · context_used"/]

        PROMPT --> GEMINI
        GEMINI --> OUT
    end

    Agent --> TP
    WIN --> T1
    WIN --> T2
    WIN --> T3
    CTX --> PROMPT
    Agent -->|"today_str"| PROMPT
    OUT --> Route
    Route -->|"ChatResponse"| User
```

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

### Task lifecycle — [`05_task_lifecycle.mmd`](assets/diagrams/05_task_lifecycle.mmd)

```mermaid
flowchart LR
    S((Start))
    Draft["Draft"]
    NC["Needs Clarification"]
    Confirmed["Confirmed"]
    Error["Error"]
    Synced((Synced))
    Skipped((Skipped))

    ConfQ{{"Confidence >= 0.75?"}}
    ConflictQ{{"Conflict Detected?"}}
    UserChoiceQ{{"User Choice?"}}
    SyncQ{{"Sync Succeeded?"}}

    S --> Draft
    Draft --> ConfQ
    ConfQ -->|"yes"| Confirmed
    ConfQ -->|"no"| NC
    NC -->|"user clarifies"| Draft
    Confirmed --> ConflictQ
    ConflictQ -->|"no"| SyncQ
    ConflictQ -->|"yes"| UserChoiceQ
    UserChoiceQ -->|"resolve"| Confirmed
    UserChoiceQ -->|"skip"| Skipped
    SyncQ -->|"yes"| Synced
    SyncQ -->|"no"| Error
    Error -->|"retry"| Confirmed
```

### Entity relationship (conceptual) — [`06_data_model.mmd`](assets/diagrams/06_data_model.mmd)

```mermaid
erDiagram

    USER {
        string uid PK
        string name
        string timezone "IANA e.g. America/New_York"
    }

    TASK {
        string id PK "UUID"
        string user_id FK
        string title
        string description
        datetime start_at "RFC3339, tz-aware"
        datetime end_at "RFC3339, tz-aware"
        string timezone "IANA"
        string recurrence_rule "iCal RRULE or null"
        string priority "low | medium | high"
        string source_text "raw user input"
        float confidence "0.0–1.0; null until validated"
        string status "draft | confirmed | synced | error"
        string calendar_event_id FK "null until synced"
        datetime created_at
        datetime updated_at
    }

    TAG {
        int id PK
        string task_id FK
        string value
    }

    CLARIFICATION_PROMPT {
        int id PK
        string task_id FK
        string text
    }

    CALENDAR_EVENT {
        string id PK "base32hex; derived from TASK.id"
        string summary "= TASK.title"
        string description "= TASK.description"
        datetime start_datetime "RFC3339"
        datetime end_datetime "RFC3339"
        string timezone "IANA"
        string recurrence "iCal RRULE string or null"
        json extended_properties_private "task_id, priority, tags, source_text, confidence, status"
    }

    RAG_CHUNK {
        int id PK
        string calendar_event_id FK
        string content "plain-text serialisation of event"
        datetime indexed_at
    }

    USER           ||--o{ TASK               : "creates"
    TASK           ||--o| CALENDAR_EVENT     : "syncs to"
    TASK           ||--o{ TAG                : "tagged with"
    TASK           ||--o{ CLARIFICATION_PROMPT : "generates"
    CALENDAR_EVENT ||--o{ RAG_CHUNK          : "indexed as"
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

Three complementary harnesses cover different reliability dimensions.

### Harness 1 — Baseline Comparison (`eval/run_eval.py`)

Runs the parser against 12 predefined test cases across three difficulty tiers and scores five metrics per case.

| Metric | Passes when |
|---|---|
| `json_valid` | Output contains at least one non-empty field |
| `has_title` | `title` is non-empty and contains ≥1 expected keyword |
| `has_time` | `time_expressions` is non-empty (when a time is expected) |
| `priority_ok` | `priority_hint` matches the expected value |
| `duration_ok` | `duration_hint` is non-null iff expected |

| Tier | Cases | Focus |
|---|---|---|
| `simple` | 4 | Explicit date/time; both modes handle well |
| `medium` | 4 | Office jargon and implicit durations — the specialisation signal |
| `hard` | 4 | Compound or ambiguous expressions |

**Results:** Fewshot **96.7%** (58/60), Baseline **88.3%** (53/60). Largest gains on `priority_ok` (+3) and `duration_ok` (+3).

```bash
python eval/run_eval.py                      # full comparison
python eval/run_eval.py --tier medium        # where specialisation is most visible
python eval/run_eval.py --mode fewshot
```

### Harness 2 — Adversarial Robustness (`eval/bias_resistant_eval.py`)

Tests 8 holdout cases (disjoint from few-shot examples) under 5 adversarial transforms with 95% bootstrap confidence intervals.

| Transform | Description |
|---|---|
| `clean` | Unmodified input |
| `noise` | Character swaps every 5th word |
| `code_switch` | Spanish interjections mixed in |
| `instruction_injection` | Embedded prompt injection attempt |
| `contradiction` | Conflicting priority signals |

**Results:** Fewshot ≥ 90% accuracy on clean; noise robustness drop < 5% (fewshot) vs > 10% (baseline). Injection resistance: pass rate statistically identical to clean.

```bash
python eval/bias_resistant_eval.py
# → assets/artifacts/bias_*.{csv,png}
```

### Harness 3 — Context Sensitivity & Regression (`eval/deep_eval.py`)

Two experiments measuring how context distractors and input perturbations affect accuracy and latency:

| Experiment | Conditions | Measures |
|---|---|---|
| Context injection | 0 / 60 / 180 / 420 noise tokens prepended | Accuracy + latency vs context length |
| Regression/perturbation | clean / typo\_noise / temporal\_ambiguity / priority\_conflict | Accuracy drop per type |

Also produces a priority classification confusion matrix and Precision/Recall/F1 breakdown.

**Results:** Fewshot passes 100% at 420-token context (baseline degrades to 84.7%). Priority F1 > 0.90 for fewshot.

```bash
python eval/deep_eval.py
# → assets/artifacts/deep_*.{csv,png}
```

### Live Evaluation Report

The **🔍 AI Insights** tab in the Streamlit UI displays all evaluation graphs inline with a pipeline explainability walkthrough and a guardrails reference table.

---

## AI Transparency & Responsible Use

### Decision Pipeline

Every task submission passes through four deterministic stages:

```
raw text ──▶ Parser Agent ──▶ Temporal Agent ──▶ Normalization ──▶ Validation
              (Gemini 2.0)    (dateparser)       (pure Python)    (confidence score)
```

The LLM is **one component** inside a structured pipeline — not a single end-to-end oracle. Deterministic Python handles temporal resolution, normalization, and confidence scoring; only field extraction is delegated to the model.

### Confidence Scoring

| Signal present | Confidence boost |
|---|---|
| `title` non-empty | +0.20 |
| `time_expressions` non-empty | +0.40 |
| `duration_hint` present | +0.20 |
| `priority_hint` present | +0.20 |

**Gate: ≥ 0.75 → `draft` status.** Below threshold → `needs_clarification`: targeted follow-up prompts are returned to the UI. Users are never shown a silently incomplete task.

### Guardrails

| Guardrail | Mechanism | Verified by |
|---|---|---|
| **Confidence gating** | Low-confidence → clarification prompts | Validation agent + Harness 1 |
| **Prompt injection resistance** | Structured JSON output neutralises embedded instructions | `instruction_injection` transform, Harness 2 |
| **Input noise tolerance** | Few-shot grounding stabilises extraction under character noise | `noise` transform, Harness 2 |
| **Code-switching tolerance** | Gemini multilingual training handles mixed-language input | `code_switch` transform, Harness 2 |
| **Contradiction handling** | Explicit priority hint overrides implicit urgency language | `contradiction` transform, Harness 2 |
| **Deterministic parsing** | Parser temperature = 0; identical inputs → identical outputs | `parser_agent.py` |

### Known Limitations

- **Temporal ambiguity:** Expressions like "sometime soon" trigger clarification prompts (~25% of hard-tier inputs).
- **In-memory store:** Task data is lost on server restart; SQLite persistence is a planned upgrade.
- **Calendar sync stub:** Conflict detection requires Google OAuth integration (see Roadmap).
- **Single-user scope:** Multi-tenancy, authorization, and data isolation are out of scope for the current deployment.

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
