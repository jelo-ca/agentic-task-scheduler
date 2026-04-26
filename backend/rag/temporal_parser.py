from __future__ import annotations

from datetime import datetime, timedelta
from typing import Tuple

import pytz

from backend.logging_utils import get_component_logger

logger = get_component_logger("rag.temporal_parser")


def extract_time_range(
    question: str,
    user_timezone: str,
    default_window_days: int = 7,
) -> Tuple[datetime, datetime]:
    logger.debug("Extracting time range for question=%r timezone=%s", question, user_timezone)
    tz = pytz.timezone(user_timezone)
    now = datetime.now(tz)

    try:
        from dateparser.search import search_dates

        settings = {
            "TIMEZONE": user_timezone,
            "RETURN_AS_TIMEZONE_AWARE": True,
            "PREFER_DATES_FROM": "future",
            "TO_TIMEZONE": user_timezone,
        }
        results = search_dates(question, settings=settings) or []
    except Exception:
        logger.exception("Date parsing failed; using default window.")
        results = []

    if not results:
        logger.debug("No date expressions found; using %s-day default window.", default_window_days)
        return now, now + timedelta(days=default_window_days)

    dates = [dt for _, dt in results]
    earliest = min(dates)
    latest = max(dates)

    if earliest == latest:
        # single date reference: 1-day buffer before, 7-day window after
        logger.debug("Single-date expression resolved.")
        return earliest - timedelta(days=1), earliest + timedelta(days=7)

    logger.debug("Date range resolved from %s to %s.", earliest, latest)
    return earliest - timedelta(days=1), latest + timedelta(days=1)
