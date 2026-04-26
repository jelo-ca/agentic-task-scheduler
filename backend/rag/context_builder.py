from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List

import pytz

from backend.api import store
from backend.logging_utils import get_component_logger
from backend.models import TaskStatus
from backend.rag.temporal_parser import extract_time_range

logger = get_component_logger("rag.context_builder")


@dataclass
class ContextChunk:
    text: str
    source: str      # "task" | "calendar" | "freebusy"
    source_id: str


def build_context(
    question: str,
    user_timezone: str,
    default_window_days: int = 7,
    max_chunks: int = 20,
) -> List[ContextChunk]:
    logger.debug("Building RAG context for question len=%s", len(question))
    start, end = extract_time_range(question, user_timezone, default_window_days)
    chunks: List[ContextChunk] = []
    chunks.extend(_task_chunks(start, end, user_timezone))
    chunks.extend(_calendar_chunks(start, end))
    chunks.extend(_freebusy_chunks(start, end))
    ranked = _rank(chunks, question, max_chunks)
    logger.debug("RAG context built with %s chunk(s).", len(ranked))
    return ranked


def _task_chunks(start: datetime, end: datetime, tz_name: str) -> List[ContextChunk]:
    tz = pytz.timezone(tz_name)
    results = []
    for task in store.get_all():
        if task.status not in (TaskStatus.CONFIRMED, TaskStatus.SYNCED):
            continue
        if task.start_at is not None:
            task_start = (
                task.start_at
                if task.start_at.tzinfo
                else tz.localize(task.start_at)
            )
            if not (start <= task_start <= end):
                continue
        results.append(ContextChunk(
            text=_fmt_task(task, tz),
            source="task",
            source_id=task.id,
        ))
    return results


def _fmt_task(task, tz) -> str:
    if task.start_at:
        local = task.start_at.astimezone(tz)
        start_str = local.strftime("%a %b %d %Y %I:%M %p %Z")
    else:
        start_str = "no time set"

    end_str = ""
    if task.end_at:
        end_str = "–" + task.end_at.astimezone(tz).strftime("%I:%M %p")

    recur = f" | recurs: {task.recurrence_rule}" if task.recurrence_rule else ""
    return (
        f"[TASK] {task.title} | {start_str}{end_str}"
        f" | priority: {task.priority.value} | status: {task.status.value}{recur}"
    )


def _calendar_chunks(start: datetime, end: datetime) -> List[ContextChunk]:
    # Phase 6: wire Google Calendar API
    return []


def _freebusy_chunks(start: datetime, end: datetime) -> List[ContextChunk]:
    # Phase 6: wire freebusy query
    return []


def _rank(chunks: List[ContextChunk], question: str, max_chunks: int) -> List[ContextChunk]:
    if len(chunks) <= max_chunks:
        return chunks
    q_tokens = set(question.lower().split())
    return sorted(
        chunks,
        key=lambda c: len(q_tokens & set(c.text.lower().split())),
        reverse=True,
    )[:max_chunks]
