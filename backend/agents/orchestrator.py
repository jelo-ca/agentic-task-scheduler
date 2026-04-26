"""Orchestrator: sequences parser → normalization → validation → TaskObject.

Temporal resolution (dateparser) and Google Calendar sync are out of scope
here and handled in later phases. This module covers the AI extraction path.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import List, Literal, Tuple

import dateparser
import pytz

from backend.agents.parser_agent import parse_task
from backend.config import DEFAULT_TIMEZONE
from backend.logging_utils import get_component_logger
from backend.models import TaskObject, TaskPriority, TaskStatus

logger = get_component_logger("agent.orchestrator")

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


def _looks_like_time_only(text: str) -> bool:
    """Heuristic for fragments like '8pm', '14:30', 'noon', 'midnight'."""
    t = text.strip().lower()
    if not t:
        return False
    if t in {"noon", "midnight"}:
        return True
    if re.search(r"\b\d{1,2}(:\d{2})?\s*(am|pm)\b", t):
        return True
    if re.search(r"\b\d{1,2}:\d{2}\b", t):
        return True
    return False


def _split_time_range(expr: str) -> tuple[str, str] | None:
    """Split common range forms: 'from X to Y', 'X to Y', 'X - Y'."""
    text = expr.strip()
    if not text:
        return None

    patterns = [
        r"^\s*from\s+(.+?)\s+to\s+(.+?)\s*$",
        r"^\s*(.+?)\s+to\s+(.+?)\s*$",
        r"^\s*(.+?)\s*-\s*(.+?)\s*$",
    ]
    for pattern in patterns:
        match = re.match(pattern, text, flags=re.IGNORECASE)
        if match:
            left = match.group(1).strip(" ,.;")
            right = match.group(2).strip(" ,.;")
            if left and right:
                return left, right
    return None


def _resolve_range(expr: str, tz: pytz.BaseTzInfo) -> tuple[datetime | None, datetime | None]:
    """Resolve a range expression into start/end datetimes when possible."""
    split = _split_time_range(expr)
    if not split:
        return None, None

    left, right = split
    start_at = _resolve_datetime(left, tz)
    if start_at is None:
        return None, None

    # If right side is only a time, anchor it to the left-side date context.
    end_at = _resolve_datetime(right, tz)
    if end_at is None:
        # Fallback: explicit same-day anchoring from parsed start datetime.
        end_at = _resolve_datetime(f"{start_at.strftime('%Y-%m-%d')} {right}", tz)
    return start_at, end_at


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


def _duration_from_hint(duration_hint: str | None) -> timedelta | None:
    """Parse common duration strings like '1 hour', '30 minutes', '2h'."""
    if not duration_hint:
        return None

    text = duration_hint.strip().lower()
    match = re.search(
        r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>hours?|hrs?|h|minutes?|mins?|m)",
        text,
    )
    if not match:
        return None

    value = float(match.group("value"))
    unit = match.group("unit")
    if unit.startswith("h"):
        return timedelta(hours=value)
    return timedelta(minutes=value)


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
    logger.debug("[OrchestratorAgent] run started mode=%s user_timezone=%s", mode, user_timezone)
    tz_name = user_timezone or DEFAULT_TIMEZONE
    try:
        tz = pytz.timezone(tz_name)
    except pytz.UnknownTimeZoneError:
        tz = pytz.timezone(DEFAULT_TIMEZONE)
        tz_name = DEFAULT_TIMEZONE
        logger.debug("Invalid timezone provided; defaulted to %s.", DEFAULT_TIMEZONE)

    # 1. Parse via Gemini
    try:
        parsed = parse_task(raw_text, mode=mode)
    except Exception as exc:
        logger.exception("[OrchestratorAgent] parser step failed.")
        task = TaskObject(source_text=raw_text, timezone=tz_name, status=TaskStatus.ERROR)
        logger.debug(
            "[OrchestratorAgent] return status=error task_id=%s clarifications=%s",
            task.id,
            [f"Parsing failed: {exc}"],
        )
        return task, "error", [f"Parsing failed: {exc}"]

    # 2. Resolve temporal expressions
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
            # Prefer duration_hint-based end times over parsing additional
            # expressions into end_at.
            continue
    if start_at is not None and end_at is None:
        hinted_duration = _duration_from_hint(parsed.get("duration_hint"))
        if hinted_duration is not None:
            end_at = start_at + hinted_duration
    logger.debug(
        "[OrchestratorAgent] temporal resolution expressions=%s start_at=%s end_at=%s",
        len(time_exprs),
        start_at.isoformat() if start_at else None,
        end_at.isoformat() if end_at else None,
    )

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

    logger.debug(
        "[OrchestratorAgent] return status=%s task=%s clarifications=%s",
        pipeline_status,
        {
            "id": task.id,
            "title": task.title,
            "priority": task.priority.value,
            "timezone": task.timezone,
            "confidence": task.confidence,
            "status": task.status.value,
            "start_at": task.start_at.isoformat() if task.start_at else None,
            "end_at": task.end_at.isoformat() if task.end_at else None,
        },
        task.clarification_prompts,
    )
    return task, pipeline_status, task.clarification_prompts
