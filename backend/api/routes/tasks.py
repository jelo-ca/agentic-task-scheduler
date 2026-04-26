from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException

from backend.agents import orchestrator
from backend.api import schemas, store
from backend.models import TaskObject, TaskStatus

router = APIRouter()


def _to_response(task: TaskObject) -> schemas.TaskResponse:
    return schemas.TaskResponse(
        id=task.id,
        title=task.title,
        description=task.description,
        start_at=task.start_at,
        end_at=task.end_at,
        timezone=task.timezone,
        recurrence_rule=task.recurrence_rule,
        priority=task.priority.value,
        tags=task.tags,
        source_text=task.source_text,
        confidence=task.confidence,
        clarification_prompts=task.clarification_prompts,
        status=task.status.value,
        calendar_event_id=task.calendar_event_id,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


@router.post("", response_model=schemas.OrchestratorResponse, status_code=201)
def create_task(body: schemas.CreateTaskRequest):
    task, pipeline_status, clarification_prompts = orchestrator.run(
        raw_text=body.raw_text,
        user_timezone=body.user_timezone,
    )
    store.save(task)
    return schemas.OrchestratorResponse(
        task=_to_response(task),
        pipeline_status=pipeline_status,
        clarification_prompts=clarification_prompts,
    )


@router.get("", response_model=List[schemas.TaskResponse])
def list_tasks(status: Optional[str] = None):
    tasks = store.get_all()
    if status:
        tasks = [t for t in tasks if t.status.value == status]
    return [_to_response(t) for t in tasks]


@router.get("/{task_id}", response_model=schemas.TaskResponse)
def get_task(task_id: str):
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return _to_response(task)


@router.patch("/{task_id}", response_model=schemas.TaskResponse)
def update_task(task_id: str, body: schemas.UpdateTaskRequest):
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.title is not None:
        task.title = body.title
    if body.description is not None:
        task.description = body.description
    store.save(task)
    return _to_response(task)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: str):
    if not store.delete(task_id):
        raise HTTPException(status_code=404, detail="Task not found")


@router.post("/{task_id}/confirm", response_model=schemas.TaskResponse)
def confirm_task(task_id: str):
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != TaskStatus.DRAFT:
        raise HTTPException(
            status_code=409,
            detail=f"Task status is '{task.status.value}', expected 'draft'",
        )
    task.status = TaskStatus.CONFIRMED
    store.save(task)
    return _to_response(task)


@router.post("/{task_id}/sync", response_model=schemas.SyncResponse)
def sync_task(task_id: str):
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status != TaskStatus.CONFIRMED:
        raise HTTPException(
            status_code=409,
            detail="Task must be confirmed before syncing",
        )
    # TODO: wire Calendar Sync Agent (Phase 5)
    return schemas.SyncResponse(
        calendar_event_id="",
        status="error",
        conflict_events=[],
    )
