from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import List, Optional


class TaskStatus(Enum):
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    SYNCED = "synced"
    ERROR = "error"


class TaskPriority(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


@dataclass
class TaskObject:
    # Core identity
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # Human-readable content
    title: str = ""
    description: str = ""

    # Temporal — stored as timezone-aware datetimes (RFC3339-compatible)
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    timezone: str = "UTC"  # IANA timezone name, e.g. "America/New_York"

    # Recurrence — iCal RRULE string, e.g. "RRULE:FREQ=WEEKLY;BYDAY=MO"
    recurrence_rule: Optional[str] = None

    # Classification
    priority: TaskPriority = TaskPriority.MEDIUM
    tags: List[str] = field(default_factory=list)

    # AI pipeline metadata
    source_text: str = ""  # raw user input passed to the orchestrator
    confidence: Optional[float] = None  # 0.0–1.0; set by Validation Agent
    clarification_prompts: List[str] = field(default_factory=list)

    # Lifecycle state machine
    status: TaskStatus = TaskStatus.DRAFT

    # Google Calendar sync
    calendar_event_id: Optional[str] = None  # populated by Calendar Sync Agent after insert/patch

    # Audit timestamps — set from Google Calendar API response on sync
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    @property
    def calendar_id_key(self) -> str:
        """Derives a stable Google Calendar event ID from our UUID.

        UUID hex chars (0-9, a-f) are a valid subset of base32hex (0-9, a-v),
        so stripping hyphens gives a 32-char ID that Calendar API accepts.
        Used for idempotent insert: events.get() before events.insert().
        """
        return self.id.replace("-", "")
