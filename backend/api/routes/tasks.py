from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, HTTPException

from backend.agents import orchestrator
from backend.api import schemas, store
from backend.logging_utils import get_component_logger
from backend.models import TaskObject, TaskStatus

router = APIRouter()
logger = get_component_logger("api.routes.tasks")
AUTO_CONFIRM_CONFIDENCE_THRESHOLD = 0.80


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
    logger.debug("POST /tasks raw_text_len=%s", len(body.raw_text))
    task, pipeline_status, clarification_prompts = orchestrator.run(
        raw_text=body.raw_text,
        user_timezone=body.user_timezone,
    )

    if (
        pipeline_status == "draft"
        and (task.confidence or 0.0) >= AUTO_CONFIRM_CONFIDENCE_THRESHOLD
    ):
        task.status = TaskStatus.CONFIRMED
        pipeline_status = TaskStatus.CONFIRMED.value
        clarification_prompts = []

    store.save(task)
    return schemas.OrchestratorResponse(
        task=_to_response(task),
        pipeline_status=pipeline_status,
        clarification_prompts=clarification_prompts,
    )


@router.get("", response_model=List[schemas.TaskResponse])
def list_tasks(status: Optional[str] = None):
    logger.debug("GET /tasks status_filter=%s", status)
    tasks = store.get_all()
    if status:
        tasks = [t for t in tasks if t.status.value == status]
    return [_to_response(t) for t in tasks]


@router.get("/{task_id}", response_model=schemas.TaskResponse)
def get_task(task_id: str):
    logger.debug("GET /tasks/%s", task_id)
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return _to_response(task)


@router.patch("/{task_id}", response_model=schemas.TaskResponse)
def update_task(task_id: str, body: schemas.UpdateTaskRequest):
    logger.debug("PATCH /tasks/%s", task_id)
    task = store.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if body.clarification_responses is not None:
        responses = [
            response.strip()
            for response in body.clarification_responses
            if isinstance(response, str) and response.strip()
        ]
        if not responses:
            raise HTTPException(
                status_code=422,
                detail="clarification_responses must include at least one non-empty response",
            )

        combined_source_text = (
            f"{task.source_text.strip()}\n\nClarifications:\n"
            + "\n".join(
                f"{index + 1}. {response}" for index, response in enumerate(responses)
            )
        ).strip()

        rerun_task, pipeline_status, clarification_prompts = orchestrator.run(
            raw_text=combined_source_text,
            user_timezone=task.timezone,
        )
        task.source_text = combined_source_text
        task.title = rerun_task.title
        task.description = rerun_task.description
        task.start_at = rerun_task.start_at
        task.end_at = rerun_task.end_at
        task.recurrence_rule = rerun_task.recurrence_rule
        task.priority = rerun_task.priority
        task.tags = rerun_task.tags
        task.confidence = rerun_task.confidence
        task.clarification_prompts = clarification_prompts

        if pipeline_status == "error":
            task.status = TaskStatus.ERROR
        elif (
            pipeline_status == "draft"
            and (task.confidence or 0.0) >= AUTO_CONFIRM_CONFIDENCE_THRESHOLD
        ):
            task.status = TaskStatus.CONFIRMED
        else:
            task.status = TaskStatus.DRAFT

    if body.title is not None:
        task.title = body.title
    if body.description is not None:
        task.description = body.description
    store.save(task)
    return _to_response(task)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: str):
    logger.debug("DELETE /tasks/%s", task_id)
    if not store.delete(task_id):
        raise HTTPException(status_code=404, detail="Task not found")


@router.post("/{task_id}/confirm", response_model=schemas.TaskResponse)
def confirm_task(task_id: str):
    logger.debug("POST /tasks/%s/confirm", task_id)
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
    logger.debug("POST /tasks/%s/sync", task_id)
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
