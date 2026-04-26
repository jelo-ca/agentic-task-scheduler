from __future__ import annotations

import re
from datetime import datetime, timedelta
from typing import List, Tuple

import dateparser
import pytz

from backend.logging_utils import get_component_logger

logger = get_component_logger("rag.temporal_parser")

# search_dates / parse often fail on noisy questions (e.g. "next week May 4th").
_MONTH_NAME_DAY = re.compile(
    r"\b("
    r"january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|"
    r"august|aug|september|sept|sep|october|oct|november|nov|december|dec"
    r")\s+"
    r"(\d{1,2})(?:st|nd|rd|th)?\b",
    re.IGNORECASE,
)
_DAY_OF_MONTH = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+of\s+("
    r"january|jan|february|feb|march|mar|april|apr|may|june|jun|july|jul|"
    r"august|aug|september|sept|sep|october|oct|november|nov|december|dec"
    r")\b",
    re.IGNORECASE,
)


def _dateparser_settings(user_timezone: str, now: datetime) -> dict:
    return {
        "TIMEZONE": user_timezone,
        "RETURN_AS_TIMEZONE_AWARE": True,
        "PREFER_DATES_FROM": "future",
        "TO_TIMEZONE": user_timezone,
        "RELATIVE_BASE": now.replace(tzinfo=None),
    }


def _search_hit_looks_like_date(text: str) -> bool:
    """Reduce false positives (e.g. search_dates matching the word 'here')."""
    t = text.lower().strip()
    if any(ch.isdigit() for ch in t):
        return True
    month_bits = (
        "jan", "feb", "mar", "apr", "may", "jun", "jul", "aug",
        "sep", "oct", "nov", "dec", "monday", "tuesday", "wednesday",
        "thursday", "friday", "saturday", "sunday", "today", "tomorrow",
        "week", "month", "year",
    )
    return any(bit in t for bit in month_bits)


def _fallback_dates_from_question(question: str, settings: dict) -> List[datetime]:
    """When search_dates returns nothing, parse explicit month/day fragments."""
    fragments: list[str] = []
    for m in _MONTH_NAME_DAY.finditer(question):
        fragments.append(m.group(0))
    for m in _DAY_OF_MONTH.finditer(question):
        fragments.append(f"{m.group(2)} {m.group(1)}")

    seen: set = set()
    out: list[datetime] = []
    for frag in fragments:
        dt = dateparser.parse(frag.strip(), settings=settings)
        if dt is None:
            continue
        key = dt.date()
        if key not in seen:
            seen.add(key)
            out.append(dt)
    if out:
        logger.debug("Resolved dates from month/day fragments: %s", [d.date() for d in out])
    return out


def extract_time_range(
    question: str,
    user_timezone: str,
    default_window_days: int = 7,
) -> Tuple[datetime, datetime]:
    logger.debug("Extracting time range for question=%r timezone=%s", question, user_timezone)
    tz = pytz.timezone(user_timezone)
    now = datetime.now(tz)
    q_lower = question.lower()

    # Fast-path common relative-day queries for predictable local windows.
    if "tomorrow" in q_lower:
        day_start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        logger.debug("Relative-day shortcut resolved for 'tomorrow': %s to %s", day_start, day_start + timedelta(days=1))
        return day_start, day_start + timedelta(days=1)
    if "today" in q_lower:
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        logger.debug("Relative-day shortcut resolved for 'today': %s to %s", day_start, day_start + timedelta(days=1))
        return day_start, day_start + timedelta(days=1)

    settings = _dateparser_settings(user_timezone, now)
    results: list = []
    try:
        from dateparser.search import search_dates

        results = search_dates(question, settings=settings) or []
    except Exception:
        logger.exception("Date parsing failed; using default window.")
        results = []

    if results:
        dates = [
            dt
            for raw, dt in results
            if _search_hit_looks_like_date(raw)
        ]
    else:
        dates = []

    if not dates:
        dates = _fallback_dates_from_question(question, settings)

    if not dates:
        logger.debug("No date expressions found; using %s-day default window.", default_window_days)
        return now, now + timedelta(days=default_window_days)

    # If the question contains explicit relative-day language, keep date-only
    # candidates aligned to that local date to avoid time-only false positives.
    if "tomorrow" in q_lower:
        target_date = (now + timedelta(days=1)).date()
        dates = [dt for dt in dates if dt.astimezone(tz).date() == target_date] or dates
    elif "today" in q_lower:
        target_date = now.date()
        dates = [dt for dt in dates if dt.astimezone(tz).date() == target_date] or dates
    earliest = min(dates)
    latest = max(dates)

    if earliest == latest:
        # single date reference: 1-day buffer before, 7-day window after
        logger.debug("Single-date expression resolved.")
        return earliest - timedelta(days=1), earliest + timedelta(days=7)

    logger.debug("Date range resolved from %s to %s.", earliest, latest)
    return earliest - timedelta(days=1), latest + timedelta(days=1)
