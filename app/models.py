"""Pydantic data models for TaskFlow."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

TaskTitle = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
]
TaskDescription = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=500),
]


class TaskStatus(StrEnum):
    """Supported task statuses."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"


class TaskPriority(StrEnum):
    """Supported task priorities."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TaskCreate(BaseModel):
    """Validated input for creating a task."""

    title: TaskTitle
    description: TaskDescription = ""
    priority: TaskPriority = TaskPriority.MEDIUM


class TaskUpdate(BaseModel):
    """Optional fields for partially updating a task."""

    title: TaskTitle | None = None
    description: TaskDescription | None = None
    status: TaskStatus | None = None
    priority: TaskPriority | None = None


class Task(BaseModel):
    """Task response supporting validation from object attributes."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    created_at: datetime
    updated_at: datetime


class TaskStats(BaseModel):
    """Aggregate task counts and completion rate."""

    total: int
    todo: int
    in_progress: int
    done: int
    completion_rate: float


class HealthResponse(BaseModel):
    """Application health and deployment metadata."""

    status: str
    app: str
    version: str
    environment: str
