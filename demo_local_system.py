"""In-process scheduler demo: same task lifecycle as the FastAPI app, no HTTP server.

Task creation uses :func:`backend.agents.orchestrator.run` (Gemini parser + dateparser).
Chat uses :func:`backend.rag.chat_agent.ask` (Gemini over RAG context). Demo tasks are
mirrored into :mod:`backend.api.store` so ``build_context`` sees them without running
uvicorn.

Requires ``GEMINI_API_KEY`` (see ``backend.config``). Heuristic helpers ``parse_task_local``
/ ``run_local`` remain for tests or tooling.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, List, Tuple

import pytz

from backend.agents import orchestrator as orchestrator_mod
from backend.agents.orchestrator import (
    _clarifications,
    _confidence,
    _duration_from_hint,
    _PRIORITY_MAP,
    _resolve_datetime,
    _resolve_range,
)
from backend.api import store as api_store
from backend.config import DEFAULT_TIMEZONE
from backend.logging_utils import get_component_logger
from backend.models import TaskObject, TaskPriority, TaskStatus
from backend.rag.chat_agent import ask as chat_ask

logger = get_component_logger("demo.local_system")

AUTO_CONFIRM_CONFIDENCE_THRESHOLD = 0.80

_tasks: dict[str, TaskObject] = {}


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _push_task_to_api_store(task: TaskObject) -> None:
    """Mirror demo task into the process-global store used by RAG ``build_context``."""
    api_store.save(task)


def _drop_task_from_api_store(task_id: str) -> None:
    api_store.delete(task_id)


def parse_task_local(raw_text: str) -> dict[str, Any]:
    """Heuristic JSON-shaped parse result compatible with orchestrator follow-on steps."""
    text = (raw_text or "").strip()
    if not text:
        return {
            "title": "",
            "time_expressions": [],
            "duration_hint": None,
            "recurrence_hint": None,
            "priority_hint": None,
            "description_fragments": [],
        }

    first_line = text.split("\n")[0].strip()
    title = first_line[:200] if len(first_line) <= 200 else first_line[:197] + "..."
    if "." in title and len(title) > 40:
        title = title.split(".")[0].strip()

    lower = text.lower()
    time_expressions: list[str] = []

    for m in re.finditer(
        r"\b(?:tomorrow|today|tonight|eod|cob|asap|eow|eom)\b",
        text,
        flags=re.IGNORECASE,
    ):
        phrase = m.group(0).strip()
        if phrase not in time_expressions:
            time_expressions.append(phrase)

    for m in re.finditer(
        r"\b(?:next|this)\s+(?:mon|tue|wed|thu|fri|sat|sun|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b[^.;\n]*",
        text,
        flags=re.IGNORECASE,
    ):
        phrase = m.group(0).strip(" ,.;")
        if phrase and phrase not in time_expressions:
            time_expressions.append(phrase)

    for m in re.finditer(
        r"\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b[^.;\n]*",
        text,
        flags=re.IGNORECASE,
    ):
        phrase = m.group(0).strip(" ,.;")
        if phrase and phrase not in time_expressions:
            time_expressions.append(phrase)

    for m in re.finditer(
        r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)\b|\b\d{1,2}:\d{2}\b",
        text,
        flags=re.IGNORECASE,
    ):
        phrase = m.group(0).strip()
        if phrase not in time_expressions:
            time_expressions.append(phrase)

    range_m = re.search(
        r"\bfrom\s+(.+?)\s+to\s+(.+?)(?:[.;]|\n|$)",
        text,
        flags=re.IGNORECASE,
    )
    if range_m:
        time_expressions.append(f"from {range_m.group(1).strip()} to {range_m.group(2).strip()}")

    if not time_expressions:
        if "tomorrow" in lower:
            time_expressions.append("tomorrow")
        elif "today" in lower:
            time_expressions.append("today")

    priority_hint: str | None = "medium"
    if any(w in lower for w in ("urgent", "asap", "critical", "immediately", "high priority")):
        priority_hint = "high"
    elif any(w in lower for w in ("low priority", "casual", "optional", "no rush", "whenever")):
        priority_hint = "low"

    duration_hint: str | None = None
    dm = re.search(
        r"(?P<dur>\d+(?:\.\d+)?)\s*(?P<u>hours?|hrs?|h|minutes?|mins?|m)\b",
        lower,
    )
    if dm:
        duration_hint = dm.group(0)

    recurrence_hint: str | None = None
    rm = re.search(r"\b(every\s+[\w\s]+?)(?:[,.;]|\n|$)", text, flags=re.IGNORECASE)
    if rm:
        recurrence_hint = rm.group(1).strip()
    elif "weekly" in lower:
        recurrence_hint = "weekly"
    elif "daily" in lower:
        recurrence_hint = "daily"

    description_fragments = [
        ln.strip() for ln in text.split("\n")[1:] if ln.strip()
    ]

    return {
        "title": title,
        "time_expressions": time_expressions[:6],
        "duration_hint": duration_hint,
        "recurrence_hint": recurrence_hint,
        "priority_hint": priority_hint,
        "description_fragments": description_fragments,
    }


def run_local(
    raw_text: str,
    user_timezone: str | None = None,
) -> Tuple[TaskObject, str, List[str]]:
    tz_name = user_timezone or DEFAULT_TIMEZONE
    try:
        tz = pytz.timezone(tz_name)
    except pytz.UnknownTimeZoneError:
        tz = pytz.timezone(DEFAULT_TIMEZONE)
        tz_name = DEFAULT_TIMEZONE

    parsed = parse_task_local(raw_text)
    time_exprs: List[str] = parsed.get("time_expressions") or []
    start_at: datetime | None = None
    end_at: datetime | None = None

    for expr in time_exprs:
        if start_at is None:
            range_start, range_end = _resolve_range(expr, tz)
            if range_start is not None:
                start_at = range_start
                end_at = range_end
            else:
                start_at = _resolve_datetime(expr, tz)
        elif end_at is None:
            continue

    if start_at is not None and end_at is None:
        hinted = _duration_from_hint(parsed.get("duration_hint"))
        if hinted is not None:
            end_at = start_at + hinted

    priority = _PRIORITY_MAP.get(
        (parsed.get("priority_hint") or "medium").lower(),
        TaskPriority.MEDIUM,
    )

    task = TaskObject(
        title=parsed.get("title") or "",
        description=" ".join(parsed.get("description_fragments") or []),
        start_at=start_at,
        end_at=end_at,
        timezone=tz_name,
        priority=priority,
        source_text=raw_text,
        status=TaskStatus.DRAFT,
        recurrence_rule=parsed.get("recurrence_hint"),
    )
    task.confidence = _confidence(parsed)
    task.clarification_prompts = _clarifications(parsed, task)

    if task.confidence >= 0.75 and not task.clarification_prompts:
        pipeline_status = "draft"
    else:
        pipeline_status = "needs_clarification"

    return task, pipeline_status, task.clarification_prompts


def _task_to_dict(task: TaskObject) -> dict[str, Any]:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "start_at": task.start_at.isoformat() if task.start_at else None,
        "end_at": task.end_at.isoformat() if task.end_at else None,
        "timezone": task.timezone,
        "recurrence_rule": task.recurrence_rule,
        "priority": task.priority.value,
        "tags": list(task.tags),
        "source_text": task.source_text,
        "confidence": task.confidence,
        "clarification_prompts": list(task.clarification_prompts),
        "status": task.status.value,
        "calendar_event_id": task.calendar_event_id,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "updated_at": task.updated_at.isoformat() if task.updated_at else None,
    }


def list_tasks() -> list[dict[str, Any]]:
    tasks = list(_tasks.values())
    tasks.sort(
        key=lambda t: (
            {"draft": 0, "confirmed": 1, "synced": 2, "error": 3}.get(t.status.value, 99),
            t.start_at.isoformat() if t.start_at else "",
            t.created_at.isoformat() if t.created_at else "",
        )
    )
    return [_task_to_dict(t) for t in tasks]


def create_task(raw_text: str, user_timezone: str) -> dict[str, Any]:
    task, pipeline_status, clarification_prompts = orchestrator_mod.run(
        raw_text, user_timezone
    )

    if (task.confidence or 0.0) >= AUTO_CONFIRM_CONFIDENCE_THRESHOLD:
        task.status = TaskStatus.CONFIRMED
        pipeline_status = TaskStatus.CONFIRMED.value
        clarification_prompts = []

    now = _now_utc()
    task.created_at = now
    task.updated_at = now
    _tasks[task.id] = task
    _push_task_to_api_store(task)
    logger.debug("demo create_task id=%s status=%s", task.id, task.status.value)

    return {
        "task": _task_to_dict(task),
        "pipeline_status": pipeline_status,
        "clarification_prompts": clarification_prompts,
    }


def confirm_task(task_id: str) -> tuple[bool, Any]:
    task = _tasks.get(task_id)
    if not task:
        return False, "Task not found"
    if task.status != TaskStatus.DRAFT:
        return False, {"detail": f"Task status is '{task.status.value}', expected 'draft'"}
    task.status = TaskStatus.CONFIRMED
    task.updated_at = _now_utc()
    _push_task_to_api_store(task)
    return True, _task_to_dict(task)


def sync_task(task_id: str) -> tuple[bool, Any]:
    task = _tasks.get(task_id)
    if not task:
        return False, "Task not found"
    if task.status != TaskStatus.CONFIRMED:
        return False, {"detail": "Task must be confirmed before syncing"}
    return True, {
        "calendar_event_id": "",
        "status": "error",
        "conflict_events": [],
    }


def delete_task(task_id: str) -> tuple[bool, Any]:
    if task_id not in _tasks:
        return False, "Task not found"
    del _tasks[task_id]
    _drop_task_from_api_store(task_id)
    return True, {}


def chat_answer(question: str, user_timezone: str) -> tuple[str, list[str]]:
    return chat_ask(question, user_timezone or DEFAULT_TIMEZONE)


def reset_demo_tasks() -> None:
    """Clear demo tasks and remove them from the mirrored API store."""
    for task_id in list(_tasks.keys()):
        _drop_task_from_api_store(task_id)
    _tasks.clear()
