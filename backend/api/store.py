from __future__ import annotations

from typing import Dict, List, Optional

from backend.logging_utils import get_component_logger
from backend.models import TaskObject

_tasks: Dict[str, TaskObject] = {}
logger = get_component_logger("api.store")


def get_all() -> List[TaskObject]:
    return list(_tasks.values())


def get(task_id: str) -> Optional[TaskObject]:
    return _tasks.get(task_id)


def save(task: TaskObject) -> None:
    _tasks[task.id] = task
    logger.debug("Stored task id=%s status=%s", task.id, task.status.value)


def delete(task_id: str) -> bool:
    if task_id in _tasks:
        del _tasks[task_id]
        logger.debug("Deleted task id=%s", task_id)
        return True
    logger.debug("Delete skipped; task id=%s not found", task_id)
    return False
