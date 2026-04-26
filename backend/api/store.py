from __future__ import annotations

from typing import Dict, List, Optional

from backend.models import TaskObject

_tasks: Dict[str, TaskObject] = {}


def get_all() -> List[TaskObject]:
    return list(_tasks.values())


def get(task_id: str) -> Optional[TaskObject]:
    return _tasks.get(task_id)


def save(task: TaskObject) -> None:
    _tasks[task.id] = task


def delete(task_id: str) -> bool:
    if task_id in _tasks:
        del _tasks[task_id]
        return True
    return False
