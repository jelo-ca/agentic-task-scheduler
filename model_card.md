# Model Card — Agentic Task Scheduler

This card describes **machine-learning models and related inference** used in this repository. It reflects configuration and code as of the documented defaults in `backend/config.py` and `.env.example`.

## Summary

| Item | Value |
|------|--------|
| **Primary generative model** | Configurable; default **`gemini-2.5-flash`** (`GEMINI_MODEL`) |
| **Fallback generative model** | Configurable; default **`gemini-2.5-flash`** (`GEMINI_FALLBACK_MODEL`), used on primary 404 / deprecated / not-found style errors |
| **Provider / API** | Google Gemini (`google-genai` client); requires `GEMINI_API_KEY` |
| **Embedding / vector model** | **None** in this codebase — “RAG” context is built from tasks/calendar windows and ranked by **token overlap** with the user question, not embeddings |
| **Downstream orchestration** | Deterministic Python (time resolution, validation, store); LLM is not the sole decision-maker |

Official capability, safety, and limitation details for the chosen Gemini model ID should be taken from [Google AI documentation](https://ai.google.dev/gemini-api/docs) for the specific model version you deploy.

## Model instances and call sites

### 1. Parser agent (`backend/agents/parser_agent.py`)

- **Role:** Extract a structured JSON object from free-form scheduling text (title, time expressions, duration, recurrence, priority hints, description fragments).
- **Prompt modes:** `baseline` (zero-shot) and `fewshot` (in-domain examples); both call the same Gemini model.
- **Decoding:** `temperature=0.0` for reproducible extraction.
- **Failure handling:** Retries once with `GEMINI_FALLBACK_MODEL` when the error indicates the primary model is unavailable.

### 2. RAG chat agent (`backend/rag/chat_agent.py`)

- **Role:** Answer natural-language questions using injected **schedule context** (tasks in a time window, etc.).
- **Context assembly:** `backend/rag/context_builder.py` — temporal filtering, chunking, and **lexical ranking** (intersection of question tokens with chunk text); no neural retriever.
- **Decoding:** `temperature=0.3` for slightly more natural answers while staying grounded in context.
- **Failure handling:** Same primary/fallback pattern as the parser.

## Environment configuration

| Variable | Required | Purpose |
|----------|----------|---------|
| `GEMINI_API_KEY` | Yes (for live LLM calls) | Authenticates Gemini API |
| `GEMINI_MODEL` | No | Primary model ID; default `gemini-2.5-flash` |
| `GEMINI_FALLBACK_MODEL` | No | Fallback model ID; default `gemini-2.5-flash` |

See `.env.example` for a copy-paste template.

## Intended use

- **In scope:** Personal / productivity scheduling assistance — parsing user text into task fields and answering questions about a **user-supplied** schedule context.
- **Out of scope:** Medical, legal, or safety-critical automation without human review; high-stakes calendar commitments without verifying outputs; any use that contradicts Google’s terms or acceptable-use policies for the Gemini API.

## Evaluation (this repo)

Parser quality is measured with local harnesses that exercise the **same** Gemini-backed parser:

- `eval/run_eval.py` — baseline vs fewshot on tiered test cases.
- `eval/bias_resistant_eval.py` — holdout/adversarial transforms; writes summaries under `assets/artifacts/` (e.g. `bias_eval_summary.csv`).
- `eval/deep_eval.py` — context injection, latency, and robustness experiments; artifacts such as `deep_eval_summary.csv`.

**Note:** Reported metrics depend on the **model ID and API version** configured when the eval was run. Re-run evals after changing `GEMINI_MODEL` to keep artifacts comparable.

## Limitations and risks

- **Hallucination:** The chat agent is instructed to use only provided context, but models can still overstate or invent details; users should verify calendar-critical answers.
- **Parser drift:** JSON extraction can fail or omit fields on unusual phrasing; the pipeline returns partial/empty structures and relies on downstream validation and UX.
- **Retrieval:** Without embeddings, relevant chunks may be missed when wording differs from stored task text; increasing `max_chunks` or improving ranking would change behavior but is not embedding-based today.
- **Third-party dependency:** Availability, pricing, latency, and policy boundaries are governed by Google’s Gemini service, not this repository.

## Versioning and reproducibility

- **Code:** Treat `GEMINI_MODEL` / `GEMINI_FALLBACK_MODEL` and the `google-genai` library version (see project dependency files) as part of the reproducibility surface.
- **Vendor models:** Google may update weights or deprecate model IDs; pin and document the IDs used in production and in any published evaluation.

## Citation (project)

When referring to this integration in documentation or papers, cite the repository and state the **exact** `GEMINI_MODEL` value and evaluation commit or date alongside any numeric results.
