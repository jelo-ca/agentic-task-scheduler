"""Orchestrator: sequences parser → normalization → validation → TaskObject.

Temporal resolution (dateparser) and Google Calendar sync are out of scope
here and handled in later phases. This module covers the AI extraction path.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Tuple

import dateparser
import pytz

from backend.agents.parser_agent import parse_task
from backend.config import DEFAULT_TIMEZONE
from backend.models import TaskObject, TaskPriority, TaskStatus

_PRIORITY_MAP = {
    "low": TaskPriority.LOW,
    "medium": TaskPriority.MEDIUM,
    "high": TaskPriority.HIGH,
}


def _resolve_datetime(expr: str, tz: pytz.BaseTzInfo) -> datetime | None:
    dt = dateparser.parse(
        expr,
        settings={
            "PREFER_DATES_FROM": "future",
            "RETURN_AS_TIMEZONE_AWARE": True,
            "TIMEZONE": str(tz),
        },
    )
    return dt


def _confidence(parsed: dict) -> float:
    """Heuristic confidence score matching Agent 5 (Validation) contract."""
    score = 0.0
    if parsed.get("title"):
        score += 0.2
    time_exprs = parsed.get("time_expressions") or []
    if time_exprs:
        score += 0.4
    if parsed.get("duration_hint"):
        score += 0.2
    if parsed.get("priority_hint"):
        score += 0.2
    return round(min(score, 1.0), 2)


def _clarifications(parsed: dict, task: TaskObject) -> List[str]:
    prompts = []
    if not parsed.get("title"):
        prompts.append("What should this event be called?")
    if not parsed.get("time_expressions"):
        prompts.append("When should this event happen?")
    if task.start_at is None and parsed.get("time_expressions"):
        prompts.append(
            "I couldn't resolve the time automatically — "
            "please specify a date and time."
        )
    return prompts


def run(
    raw_text: str,
    user_timezone: str | None = None,
    mode: Literal["baseline", "fewshot"] = "fewshot",
) -> Tuple[TaskObject, str, List[str]]:
    """Run the orchestration pipeline on *raw_text*.

    Returns
    -------
    (task, pipeline_status, clarification_prompts)
    pipeline_status: "draft" | "needs_clarification" | "error"
    """
    tz_name = user_timezone or DEFAULT_TIMEZONE
    try:
        tz = pytz.timezone(tz_name)
    except pytz.UnknownTimeZoneError:
        tz = pytz.timezone(DEFAULT_TIMEZONE)
        tz_name = DEFAULT_TIMEZONE

    # 1. Parse via Gemini
    try:
        parsed = parse_task(raw_text, mode=mode)
    except Exception as exc:
        task = TaskObject(source_text=raw_text, timezone=tz_name, status=TaskStatus.ERROR)
        return task, "error", [f"Parsing failed: {exc}"]

    # 2. Resolve temporal expressions
    time_exprs: List[str] = parsed.get("time_expressions") or []
    start_at: datetime | None = None
    end_at: datetime | None = None

    for expr in time_exprs:
        if start_at is None:
            start_at = _resolve_datetime(expr, tz)
        elif end_at is None:
            end_at = _resolve_datetime(expr, tz)

    # 3. Normalize → TaskObject
    priority = _PRIORITY_MAP.get(
        (parsed.get("priority_hint") or "medium").lower(), TaskPriority.MEDIUM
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
    )

    # 4. Validate + score confidence
    task.confidence = _confidence(parsed)
    task.clarification_prompts = _clarifications(parsed, task)

    # 5. Determine pipeline status
    if task.confidence >= 0.75 and not task.clarification_prompts:
        pipeline_status = "draft"
    else:
        pipeline_status = "needs_clarification"

    return task, pipeline_status, task.clarification_prompts
