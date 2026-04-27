"""Orchestrator: sequences parser → normalization → validation → TaskObject.

Temporal resolution (dateparser) and Google Calendar sync are out of scope
here and handled in later phases. This module covers the AI extraction path.
"""
from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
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

# dateparser often returns None for English phrases like "next Friday" / "next week Friday"
# (see dateparser 1.4). Resolve those explicitly; Python weekday(): Monday=0 .. Sunday=6.
_WEEKDAY_WORD_TO_INDEX = {
    "monday": 0,
    "mon": 0,
    "tuesday": 1,
    "tue": 1,
    "tues": 1,
    "wednesday": 2,
    "wed": 2,
    "thursday": 3,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "friday": 4,
    "fri": 4,
    "saturday": 5,
    "sat": 5,
    "sunday": 6,
    "sun": 6,
}

_WEEKDAY_NAME_RE = (
    r"(monday|mon|tuesday|tues|tue|wednesday|wed|thursday|thurs|thur|thu|"
    r"friday|fri|saturday|sat|sunday|sun)"
)


def _first_weekday_on_or_after(d: date, weekday: int) -> date:
    delta = (weekday - d.weekday()) % 7
    return d + timedelta(days=delta)


def _has_explicit_clock_in_text(text: str) -> bool:
    """True if the user named a wall-clock time.

    Date-only phrases must not yield a concrete start time — they go to
    clarification instead of defaulting to noon or *now*'s clock.
    """
    low = text.strip().lower()
    if not low:
        return False
    if re.search(r"\bnoon\b", low):
        return True
    if re.search(r"\bmidnight\b", low):
        return True
    if re.search(r"\b\d{1,2}(:\d{2})?\s*(am|pm)\b", low):
        return True
    if re.search(r"\b\d{1,2}:\d{2}\b", low):
        return True
    if re.search(r"\b(?:at|@)\s*\d", low):
        return True
    return False


def _is_week_only_expression(text: str) -> bool:
    """True for vague week-level phrases like 'next week' without a day/date."""
    low = text.strip().lower()
    if not low:
        return False
    has_week_phrase = bool(re.search(r"\b(next|this)\s+week\b", low))
    if not has_week_phrase:
        return False
    has_weekday = bool(re.search(rf"\b{_WEEKDAY_NAME_RE}\b", low))
    has_numeric_date = bool(
        re.search(
            r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b",
            low,
        )
    )
    has_month_name = bool(
        re.search(
            r"\b(january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|"
            r"august|aug|september|sep|sept|october|oct|november|nov|december|dec)\b",
            low,
        )
    )
    return not (has_weekday or has_numeric_date or has_month_name)


def _parse_clock_on_date(expr: str, day: date, tz: pytz.BaseTzInfo) -> datetime:
    """Attach a wall time from *expr* to *day* in *tz* (default noon if no clock found)."""
    low = expr.lower()
    hour, minute = 12, 0
    matched_clock = False

    if re.search(r"\bnoon\b", low):
        hour, minute = 12, 0
        matched_clock = True
    elif re.search(r"\bmidnight\b", low):
        hour, minute = 0, 0
        matched_clock = True
    else:
        m = re.search(
            r"\b(?:at|@)\s*(\d{1,2})(?::(\d{2}))?(?:\s*(am|pm))?\b",
            low,
        )
        if m:
            matched_clock = True
            h = int(m.group(1))
            minute = int(m.group(2) or 0)
            mer = (m.group(3) or "").lower()
            if mer == "pm" and h != 12:
                h += 12
            elif mer == "am" and h == 12:
                h = 0
            elif not mer:
                if h == 12:
                    pass
                elif 1 <= h <= 7:
                    h += 12
            hour = h
        else:
            m2 = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", low)
            if m2:
                matched_clock = True
                h = int(m2.group(1))
                minute = int(m2.group(2) or 0)
                mer = (m2.group(3) or "").lower()
                if mer == "pm" and h != 12:
                    h += 12
                elif mer == "am" and h == 12:
                    h = 0
                hour = h

    if not matched_clock:
        hour, minute = 12, 0

    naive = datetime.combine(day, time(hour, minute, 0))
    return tz.localize(naive, is_dst=None)


def _resolve_next_weekday_language(expr: str, tz: pytz.BaseTzInfo) -> datetime | None:
    """Handle 'next week Friday', 'next Friday', 'this Friday' when dateparser fails."""
    text = expr.strip()
    if not text:
        return None
    low = text.lower()
    today = datetime.now(tz).date()

    m_next_week = re.search(rf"\bnext\s+week\s+{_WEEKDAY_NAME_RE}\b", low)
    m_weekday_next_week = re.search(rf"\b{_WEEKDAY_NAME_RE}\s+next\s+week\b", low)
    if m_next_week or m_weekday_next_week:
        if not _has_explicit_clock_in_text(expr):
            return None
        weekday_match = m_next_week or m_weekday_next_week
        wd = _WEEKDAY_WORD_TO_INDEX[weekday_match.group(1)]
        first = _first_weekday_on_or_after(today, wd)
        target_day = first + timedelta(days=7)
        dt = _parse_clock_on_date(expr, target_day, tz)
        logger.debug(
            "[OrchestratorAgent] next-week weekday resolved expr=%r -> %s",
            expr,
            dt.isoformat(),
        )
        return dt

    m_next = re.search(rf"\bnext\s+{_WEEKDAY_NAME_RE}\b", low)
    if m_next:
        if not _has_explicit_clock_in_text(expr):
            return None
        wd = _WEEKDAY_WORD_TO_INDEX[m_next.group(1)]
        first = _first_weekday_on_or_after(today, wd)
        if first == today:
            first = first + timedelta(days=7)
        dt = _parse_clock_on_date(expr, first, tz)
        logger.debug(
            "[OrchestratorAgent] next weekday resolved expr=%r -> %s",
            expr,
            dt.isoformat(),
        )
        return dt

    m_this = re.search(rf"\bthis\s+{_WEEKDAY_NAME_RE}\b", low)
    if m_this:
        if not _has_explicit_clock_in_text(expr):
            return None
        wd = _WEEKDAY_WORD_TO_INDEX[m_this.group(1)]
        target_day = _first_weekday_on_or_after(today, wd)
        dt = _parse_clock_on_date(expr, target_day, tz)
        logger.debug(
            "[OrchestratorAgent] this-week weekday resolved expr=%r -> %s",
            expr,
            dt.isoformat(),
        )
        return dt

    return None


def _resolve_datetime(expr: str, tz: pytz.BaseTzInfo) -> datetime | None:
    if _is_week_only_expression(expr):
        return None

    parsed = _resolve_next_weekday_language(expr, tz)
    if parsed is not None:
        return parsed

    now = datetime.now(tz)
    settings = {
        "PREFER_DATES_FROM": "future",
        "RETURN_AS_TIMEZONE_AWARE": True,
        "TIMEZONE": str(tz),
        "TO_TIMEZONE": str(tz),
        "RELATIVE_BASE": now.replace(tzinfo=None),
    }
    dt = dateparser.parse(expr.strip(), settings=settings)
    if dt is None:
        return None
    if not _has_explicit_clock_in_text(expr):
        return None
    return dt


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
    if (
        start_at is None
        and right
        and _has_explicit_clock_in_text(right)
        and not _has_explicit_clock_in_text(left)
    ):
        merged = f"{left} {right}".strip()
        if merged != left:
            start_at = _resolve_datetime(merged, tz)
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
        combined_expr = " ".join(str(expr) for expr in (parsed.get("time_expressions") or []))
        if _is_week_only_expression(combined_expr):
            prompts.append("Which day next week should this happen?")
        if not _has_explicit_clock_in_text(combined_expr):
            prompts.append(
                "What time should this be scheduled? "
                "A date or day was mentioned, but no time of day."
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
