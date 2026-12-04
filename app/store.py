"""Thread-safe in-memory task storage for TaskFlow."""

from datetime import UTC, datetime
from threading import RLock

from app.models import Task, TaskCreate, TaskPriority, TaskStats, TaskStatus, TaskUpdate


class TaskStore:
    """Manage tasks under a reentrant lock and return independent task copies."""

    def __init__(self) -> None:
        """Initialize an empty store with identifiers starting at one."""
        self._lock = RLock()
        self._tasks: dict[int, Task] = {}
        self._next_id = 1

    def list_tasks(self, status: TaskStatus | None = None) -> list[Task]:
        """Return task copies ordered by descending identifier, optionally filtered."""
        with self._lock:
            return [
                task.model_copy(deep=True)
                for task in sorted(self._tasks.values(), key=lambda task: task.id, reverse=True)
                if status is None or task.status == status
            ]

    def get_task(self, task_id: int) -> Task | None:
        """Return an independent copy of a task, or None when it is missing."""
        with self._lock:
            task = self._tasks.get(task_id)
            return task.model_copy(deep=True) if task is not None else None

    def create_task(self, payload: TaskCreate) -> Task:
        """Create a TODO task with a unique identifier and UTC timestamps."""
        with self._lock:
            now = datetime.now(UTC)
            task = Task(
                id=self._next_id,
                title=payload.title,
                description=payload.description,
                status=TaskStatus.TODO,
                priority=payload.priority,
                created_at=now,
                updated_at=now,
            )
            self._tasks[task.id] = task
            self._next_id += 1
            return task.model_copy(deep=True)

    def update_task(self, task_id: int, payload: TaskUpdate) -> Task | None:
        """Apply explicitly provided non-None fields and refresh the UTC update time."""
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return None

            changes = payload.model_dump(exclude_unset=True, exclude_none=True)
            changes["updated_at"] = datetime.now(UTC)
            updated_task = task.model_copy(update=changes, deep=True)
            self._tasks[task_id] = updated_task
            return updated_task.model_copy(deep=True)

    def delete_task(self, task_id: int) -> bool:
        """Delete a task and report whether it existed."""
        with self._lock:
            return self._tasks.pop(task_id, None) is not None

    def get_stats(self) -> TaskStats:
        """Return consistent task counts and the completion percentage."""
        with self._lock:
            counts = dict.fromkeys(TaskStatus, 0)
            for task in self._tasks.values():
                counts[task.status] += 1

            total = len(self._tasks)
            done = counts[TaskStatus.DONE]
            return TaskStats(
                total=total,
                todo=counts[TaskStatus.TODO],
                in_progress=counts[TaskStatus.IN_PROGRESS],
                done=done,
                completion_rate=round((done / total) * 100, 1) if total else 0.0,
            )

    def reset(self) -> None:
        """Remove all tasks and restart identifier allocation at one."""
        with self._lock:
            self._tasks.clear()
            self._next_id = 1

    def seed_demo_data(self) -> None:
        """Populate an empty store with three Vietnamese CI/CD starter tasks."""
        with self._lock:
            if self._tasks:
                return

            starter_tasks = (
                (
                    TaskCreate(
                        title="Thiết lập kho mã nguồn Git",
                        description="Khởi tạo kho mã nguồn và cấu hình nhánh chính cho dự án.",
                        priority=TaskPriority.HIGH,
                    ),
                    TaskStatus.DONE,
                ),
                (
                    TaskCreate(
                        title="Xây dựng quy trình CI",
                        description="Tự động kiểm tra mã nguồn và chạy kiểm thử khi có thay đổi.",
                        priority=TaskPriority.HIGH,
                    ),
                    TaskStatus.IN_PROGRESS,
                ),
                (
                    TaskCreate(
                        title="Cấu hình triển khai CD",
                        description="Tự động triển khai ứng dụng khi quy trình CI thành công.",
                        priority=TaskPriority.MEDIUM,
                    ),
                    TaskStatus.TODO,
                ),
            )
            for payload, status in starter_tasks:
                task = self.create_task(payload)
                if status != TaskStatus.TODO:
                    self.update_task(task.id, TaskUpdate(status=status))
