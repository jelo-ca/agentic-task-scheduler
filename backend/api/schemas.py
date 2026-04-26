from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class CreateTaskRequest(BaseModel):
    raw_text: str
    user_timezone: str = "America/Los_Angeles"


class UpdateTaskRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    clarification_responses: Optional[List[str]] = None


class TaskResponse(BaseModel):
    id: str
    title: str
    description: str
    start_at: Optional[datetime]
    end_at: Optional[datetime]
    timezone: str
    recurrence_rule: Optional[str]
    priority: str
    tags: List[str]
    source_text: str
    confidence: Optional[float]
    clarification_prompts: List[str]
    status: str
    calendar_event_id: Optional[str]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]


class OrchestratorResponse(BaseModel):
    task: TaskResponse
    pipeline_status: str  # "draft" | "needs_clarification" | "error"
    clarification_prompts: List[str]


class BusyWindow(BaseModel):
    start: str
    end: str


class FreeBusyResponse(BaseModel):
    busy: List[BusyWindow]


class ChatRequest(BaseModel):
    question: str
    user_timezone: str = "America/Los_Angeles"


class ChatResponse(BaseModel):
    answer: str
    context_used: List[str]


class SyncResponse(BaseModel):
    calendar_event_id: str
    status: str  # "synced" | "conflict_detected" | "error"
    conflict_events: List[dict]


class HealthResponse(BaseModel):
    status: str
    version: str
