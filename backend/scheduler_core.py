from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional
from enum import Enum, auto

from backend.logging_utils import get_component_logger

logger = get_component_logger("scheduler.core")


class TaskStatus(Enum):
    PENDING = auto()
    COMPLETED = auto()
    SKIPPED = auto()


@dataclass
class PriorityWeights:
    urgency_weight: float = 0.6
    user_importance_weight: float = 0.4


@dataclass
class TaskPriorityFactors:
    urgency: int
    user_importance: int

    def compute_score(self, weights: PriorityWeights = None) -> float:
        w = weights or PriorityWeights()
        return (
            self.urgency * w.urgency_weight
            + self.user_importance * w.user_importance_weight
        )

    def to_label(self, weights: PriorityWeights = None) -> str:
        score = self.compute_score(weights)
        if score >= 4.0:
            return "critical"
        if score >= 3.0:
            return "high"
        if score >= 2.0:
            return "medium"
        return "low"


@dataclass
class ConflictResult:
    """Result of a conflict detection check."""

    conflicts: List["PetTask"]
    suggested_start: Optional[datetime]


@dataclass
class AnimalProfile:
    uid: str
    species: str
    breed: str
    lifeStage: str
    defaultCareGuidelines: str

    def displayName(self) -> str:
        """Returns formatted display name of the animal profile."""
        return f"{self.breed} ({self.species}) - {self.lifeStage}"


@dataclass
class Pet:
    uid: str
    name: str
    animalProfileId: str
    birthDate: date
    weightKg: float
    medicalNotes: str = ""
    tasks: List["PetTask"] = field(default_factory=list)

    def updateInfo(self, name: str, weightKg: float, medicalNotes: str) -> None:
        """Updates pet information."""
        self.name = name
        self.weightKg = weightKg
        self.medicalNotes = medicalNotes

    def calculateAge(self, today: date) -> int:
        """Calculates age based on birth date."""
        age = today.year - self.birthDate.year
        if (today.month, today.day) < (self.birthDate.month, self.birthDate.day):
            age -= 1
        return age

    def addTask(self, task: "PetTask") -> bool:
        """Adds a task to this pet's task list."""
        if task.petId != self.uid:
            return False
        self.tasks.append(task)
        return True

    def updateTask(self, taskId: str, updates: Dict) -> bool:
        """Updates a task associated with this pet."""
        for task in self.tasks:
            if task.uid == taskId:
                for key, value in updates.items():
                    if hasattr(task, key):
                        setattr(task, key, value)
                return True
        return False

    def completeTask(self, taskId: str, completedAt: datetime) -> bool:
        """Marks a task as complete for this pet."""
        for task in self.tasks:
            if task.uid == taskId:
                task.status = TaskStatus.COMPLETED
                task.lastCompletedAt = completedAt
                return True
        return False

    def removeTask(self, taskId: str) -> bool:
        """Removes a task from this pet's task list by uid."""
        for i, task in enumerate(self.tasks):
            if task.uid == taskId:
                self.tasks.pop(i)
                return True
        return False

    def getDueTasks(self, windowStart: datetime, windowEnd: datetime) -> List["PetTask"]:
        """Returns tasks due in the provided time window."""
        return [t for t in self.tasks if windowStart <= t.dueAt <= windowEnd]

    def __repr__(self) -> str:
        """Returns a string representation of the pet."""
        return f"<Pet name={self.name}>"


@dataclass
class PetTask:
    uid: str
    petId: str
    title: str
    careType: str
    instructions: str
    dueAt: datetime
    startAt: datetime
    endAt: datetime
    estimatedMinutes: int
    status: TaskStatus
    priority: str
    reminderMinutesBefore: int
    isRecurring: bool
    recurrenceRule: str = ""
    lastCompletedAt: datetime = None
    nextDueAt: datetime = None
    priority_factors: Optional[TaskPriorityFactors] = None

    def validateForPet(self, p: Pet) -> bool:
        """Validates if the task can be assigned to the pet."""
        if self.petId != p.uid:
            return False
        return True

    def markCompleted(self) -> None:
        """Marks the task as completed and updates status."""
        self.status = TaskStatus.COMPLETED
        self.lastCompletedAt = datetime.now()

    def reschedule(self, newDueAt=None, newStartAt=None, newEndAt=None) -> None:
        """Reschedules the task start, end, OR due time."""
        if newDueAt is not None:
            self.dueAt = newDueAt
        if newStartAt is not None:
            self.startAt = newStartAt
        if newEndAt is not None:
            self.endAt = newEndAt

    def isOverdue(self) -> bool:
        """Checks if task is overdue."""
        return self.status == TaskStatus.PENDING and self.dueAt < datetime.now()

    def __repr__(self) -> str:
        """Returns a string representation of the pet task."""
        return f"<Task={self.title} startTime={self.startAt.time()} endTime={self.endAt.time()} dueAt={self.dueAt} status={self.status.name}>"


@dataclass
class User:
    uid: str
    name: str
    phoneNumber: str
    timezone: str
    pets: List[Pet] = field(default_factory=list)

    def addPet(self, pet: Pet) -> None:
        """Adds a pet to the user's pet list."""
        self.pets.append(pet)

    def removePet(self, petId: str) -> None:
        """Removes a pet from the user's pet list."""
        self.pets = [p for p in self.pets if p.uid != petId]

    def getPet(self, petId: str) -> Pet:
        """Returns the pet that matches the provided pet ID."""
        for pet in self.pets:
            if pet.uid == petId:
                return pet
        return None

    def getUpcomingPetTasks(self, days: int) -> List["PetTask"]:
        """Returns upcoming tasks across all pets within the given window."""
        now = datetime.now()
        window_end = now + timedelta(days=days)
        tasks = []
        for pet in self.pets:
            tasks.extend(pet.getDueTasks(now, window_end))
        return tasks

    def __repr__(self):
        """Returns a string representation of the user."""
        return f"<User name={self.name}>"


class PetTaskScheduler:
    """Scheduler for creating and managing pet tasks."""

    def __init__(self):
        self._tasks: Dict[str, PetTask] = {}
        logger.debug("PetTaskScheduler initialized.")

    def createTaskForPet(self, pet: Pet, task: PetTask) -> bool:
        """Creates a task for a specific pet."""
        if not pet.addTask(task):
            logger.debug("Task create rejected for pet=%s task=%s", pet.uid, task.uid)
            return False
        self._tasks[task.uid] = task
        logger.debug("Task created for pet=%s task=%s", pet.uid, task.uid)
        return True

    def _next_available_slot(self, candidate: PetTask) -> datetime:
        """Returns earliest start time that does not overlap pending tasks."""
        duration = candidate.endAt - candidate.startAt
        all_pending = sorted(
            (
                t
                for t in self._tasks.values()
                if t.uid != candidate.uid and t.status == TaskStatus.PENDING
            ),
            key=lambda t: t.startAt,
        )
        try_start = candidate.startAt
        for task in all_pending:
            if try_start + duration <= task.startAt:
                break
            if task.endAt > try_start:
                try_start = task.endAt
        return try_start

    def detectPetTaskConflicts(self, pet: Pet, candidate: PetTask) -> ConflictResult:
        """Detects scheduling conflicts for a pet task candidate."""
        conflicts = [
            t
            for t in pet.tasks
            if t.uid != candidate.uid
            and t.status == TaskStatus.PENDING
            and t.startAt < candidate.endAt
            and t.endAt > candidate.startAt
        ]
        suggested_start = self._next_available_slot(candidate) if conflicts else None
        return ConflictResult(conflicts=conflicts, suggested_start=suggested_start)

    def warnConflict(self, candidate: PetTask) -> str:
        """Returns warning text for overlapping pending tasks."""
        conflicts = [
            t
            for t in self._tasks.values()
            if t.uid != candidate.uid
            and t.status == TaskStatus.PENDING
            and t.startAt < candidate.endAt
            and t.endAt > candidate.startAt
        ]
        if not conflicts:
            return ""
        names = ", ".join(
            f'"{t.title}" (pet {t.petId})' if t.petId != candidate.petId else f'"{t.title}"'
            for t in conflicts
        )
        suggested = self._next_available_slot(candidate)
        logger.debug(
            "Conflict detected for task=%s conflicts=%s",
            candidate.uid,
            len(conflicts),
        )
        return (
            f"Warning: '{candidate.title}' conflicts with {names} "
            f"scheduled at {candidate.startAt.strftime('%H:%M')}. "
            f"Suggested next slot: {suggested.strftime('%H:%M')}."
        )

    def autoScheduleRecurringTasks(self, pet: Pet, windowDays: int) -> List[PetTask]:
        """Auto-schedules recurring tasks for a pet."""
        import uuid

        scheduled = []
        window_end = datetime.now() + timedelta(days=windowDays)
        deltas = {"daily": timedelta(days=1), "weekly": timedelta(weeks=1)}

        for task in list(pet.tasks):
            if not task.isRecurring or task.recurrenceRule.lower() not in deltas:
                continue
            delta = deltas[task.recurrenceRule.lower()]
            duration = task.endAt - task.startAt
            current = (task.nextDueAt or task.dueAt) + delta

            while current <= window_end:
                new_task = PetTask(
                    uid=str(uuid.uuid4()),
                    petId=task.petId,
                    title=task.title,
                    careType=task.careType,
                    instructions=task.instructions,
                    dueAt=current,
                    startAt=current,
                    endAt=current + duration,
                    estimatedMinutes=task.estimatedMinutes,
                    status=TaskStatus.PENDING,
                    priority=task.priority,
                    reminderMinutesBefore=task.reminderMinutesBefore,
                    isRecurring=task.isRecurring,
                    recurrenceRule=task.recurrenceRule,
                )
                pet.tasks.append(new_task)
                self._tasks[new_task.uid] = new_task
                scheduled.append(new_task)
                current += delta

            task.nextDueAt = current
        return scheduled

    def getPetAgenda(self, pet: Pet, day: date) -> List[PetTask]:
        """Returns all tasks for a pet on the provided day."""
        return [t for t in pet.tasks if t.dueAt.date() == day]

    def sort_by_time(self, tasks: List[PetTask]) -> List[PetTask]:
        """Returns tasks sorted by startAt time."""
        return sorted(tasks, key=lambda t: t.startAt)

    def sort_by_completion(self, tasks: List[PetTask]) -> List[PetTask]:
        """Returns tasks sorted by status: PENDING first, COMPLETED second, SKIPPED last."""
        order = {TaskStatus.PENDING: 0, TaskStatus.COMPLETED: 1, TaskStatus.SKIPPED: 2}
        return sorted(tasks, key=lambda t: order[t.status])

    def sort_by_priority(
        self,
        tasks: List[PetTask],
        weights: PriorityWeights = None,
        descending: bool = True,
    ) -> List[PetTask]:
        """Returns tasks sorted by computed priority score."""

        def key(task: PetTask):
            if task.priority_factors is None:
                return -1.0
            return task.priority_factors.compute_score(weights)

        return sorted(tasks, key=key, reverse=descending)

    def sort_by_pet_name(self, tasks: List[PetTask], pets: List[Pet]) -> List[PetTask]:
        """Returns tasks sorted alphabetically by associated pet name."""
        name_map = {pet.uid: pet.name for pet in pets}
        return sorted(tasks, key=lambda t: name_map.get(t.petId, ""))

    def completeTask(self, pet: Pet, taskId: str, completedAt: datetime) -> "PetTask | None":
        """Marks a task complete and spawns next instance if recurring."""
        import uuid

        if not pet.completeTask(taskId, completedAt):
            logger.debug("Complete task failed; task=%s not found on pet=%s", taskId, pet.uid)
            return None

        task = self._tasks.get(taskId)
        if task is None or not task.isRecurring:
            logger.debug("Task completed without recurrence follow-up. task=%s", taskId)
            return None

        deltas = {"daily": timedelta(days=1), "weekly": timedelta(weeks=1)}
        delta = deltas.get(task.recurrenceRule.lower(), None)
        if delta is None:
            logger.debug("Recurring task=%s has unsupported rule=%s", taskId, task.recurrenceRule)
            return None

        duration = task.endAt - task.startAt
        next_due = task.dueAt + delta
        new_task = PetTask(
            uid=str(uuid.uuid4()),
            petId=task.petId,
            title=task.title,
            careType=task.careType,
            instructions=task.instructions,
            dueAt=next_due,
            startAt=next_due,
            endAt=next_due + duration,
            estimatedMinutes=task.estimatedMinutes,
            status=TaskStatus.PENDING,
            priority=task.priority,
            reminderMinutesBefore=task.reminderMinutesBefore,
            isRecurring=task.isRecurring,
            recurrenceRule=task.recurrenceRule,
        )
        pet.tasks.append(new_task)
        self._tasks[new_task.uid] = new_task
        task.nextDueAt = next_due
        logger.debug("Spawned recurring follow-up task=%s from task=%s", new_task.uid, taskId)
        return new_task

    def skipTask(self, taskId: str, reason: str) -> bool:
        """Skips a task with a reason."""
        task = self._tasks.get(taskId)
        if task is None:
            logger.debug("Skip failed; task=%s not found reason=%s", taskId, reason)
            return False
        task.status = TaskStatus.SKIPPED
        logger.debug("Task skipped task=%s reason=%s", taskId, reason)
        return True
