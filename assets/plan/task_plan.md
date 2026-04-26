# Task Plan: Multiagent Personal Scheduler Restructure

## Goal
Restructure this project into a frontend/backend multiagent personal scheduler that:
- accepts plain text scheduling input,
- uses an agent orchestrator to transform input into normalized task objects,
- displays tasks in a frontend UI,
- syncs tasks with Google Calendar, and
- includes a scheduler chatbot that uses RAG grounded in calendar context.

## Scope
- Architecture and execution plan only (no feature implementation in this phase).
- Planning artifacts live in `assets/plan`.

## Phases
| Phase | Name | Status | Output |
|---|---|---|---|
| 1 | Baseline and constraints capture | complete | Current-state assumptions and technical boundaries |
| 2 | Target architecture definition | complete | Multiagent architecture, frontend/backend boundaries, data flow |
| 3 | Agent design and contracts | complete | Orchestrator, parser, normalization, sync, and chatbot contracts |
| 4 | Data model and API surface | complete | Task schema, calendar sync schema, API endpoints, event contracts |
| 5 | RAG design for scheduler chatbot | complete | Retrieval pipeline, indexing cadence, prompt/context strategy |
| 6 | Few-shot specialization | complete | parser_agent.py baseline vs fewshot modes; measurable delta via eval harness |
| 7 | Test harness and evaluation script | complete | eval/run_eval.py — per-case scores, confidence, baseline vs fewshot delta table |
| 8 | Streamlit scheduler UI | complete | PawPal-themed personal scheduler dashboard wired to backend tasks/chat APIs |

## Architecture Decisions (Living)
1. Use strict frontend/backend separation:
   - Frontend: task visualization, chat UI, authentication/session UX.
   - Backend: orchestration, parsing, task generation, calendar sync, RAG pipeline.
2. Treat "task object" as canonical shared contract across all agents and APIs.
3. Use asynchronous orchestration for task extraction and calendar sync to improve reliability.
4. Calendar is source of truth for temporal context in chatbot retrieval.
5. Keep a compatibility shim at repo root so existing imports continue to work while moving backend code into `backend/`.
6. Use a Gemini API key for both AI agents:
   - Orchestrator agent calls Gemini for plain-text-to-task transformation.
   - Scheduler chatbot agent calls Gemini for RAG-grounded response generation.

## Proposed System Components
### Frontend
- Task dashboard (list/calendar views)
- Natural-language input composer
- Scheduler chatbot interface
- Sync status and conflict resolution UI

### Backend
- API Gateway (REST initially; optional WebSocket for chat streaming)
- Agent Orchestrator
- Text-to-Task Agent pipeline
  - intent extraction
  - temporal parsing
  - task normalization
  - validation/scoring
- Google Calendar Sync Service
- RAG Service for scheduler chatbot
  - ingestion/indexing
  - retrieval
  - answer generation

## Dependencies to Plan For
- Google Calendar API OAuth + token lifecycle
- Vector store for RAG index (calendar-derived embeddings)
- Message queue/background worker for retries and sync jobs
- Observability stack (request tracing + sync error monitoring)

## Deliverables
- Detailed architecture blueprint (modules, sequence diagrams, contracts)
- Data schema definitions
- API specification draft
- Milestone-based execution roadmap
- Risk register + mitigation playbook
- Streamlit frontend for personal scheduling workflows (task composer, board, chat panel)

## Open Questions
~~1. Preferred backend stack (continue Python vs split stack)?~~ → Full Python.
~~2. Preferred frontend framework and hosting target?~~ → Streamlit, local.
~~3. Expected scale (single-user now, multi-user later)?~~ → Single-user only.
~~4. Real-time chat response requirements vs polling acceptable?~~ → Event-based (Streamlit model).
~~5. Calendar conflict policy (overwrite, merge, or ask user)?~~ → Prompt user; future: analyze + suggest resolution.

## Errors Encountered
| Error | Attempt | Resolution |
|---|---|---|
| Catchup script path not found (`...\\.claude\\skills\\...`) | 1 | Used plugin-cache script path `...\\.claude\\plugins\\cache\\planning-with-files\\...\\session-catchup.py` |

## Completion Criteria
- All phases marked `complete`.
- A clear implementation-ready plan exists for orchestrator, calendar sync, and RAG chatbot.
- Frontend/backend separation and interfaces are explicitly documented.
- Streamlit UI is runnable locally and wired to `/tasks` and `/chat` endpoints.
