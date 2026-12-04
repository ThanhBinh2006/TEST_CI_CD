"""FastAPI application and HTTP routes for TaskFlow."""

from os import getenv
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.models import HealthResponse, Task, TaskCreate, TaskStats, TaskStatus, TaskUpdate
from app.store import TaskStore

STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(store: TaskStore | None = None, *, seed_demo: bool = True) -> FastAPI:
    """Create an application with an optional store and seeded demo tasks."""
    task_store = TaskStore() if store is None else store
    if seed_demo:
        task_store.seed_demo_data()

    fastapi_app = FastAPI(title="TaskFlow")
    fastapi_app.state.store = task_store

    if STATIC_DIR.is_dir():
        fastapi_app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @fastapi_app.get("/", include_in_schema=False)
    def index() -> Response:
        """Serve the frontend when available, otherwise return an API greeting."""
        index_path = STATIC_DIR / "index.html"
        if index_path.is_file():
            return FileResponse(index_path)
        return JSONResponse(content={"message": "TaskFlow API is running. Visit /docs"})

    @fastapi_app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Return application health and deployment metadata."""
        return HealthResponse(
            status="broken",
            app="TaskFlow",
            version=getenv("APP_VERSION", "1.0.0"),
            environment=getenv("APP_ENV", "development"),
        )

    @fastapi_app.get("/api/stats", response_model=TaskStats)
    def get_stats() -> TaskStats:
        """Return aggregate task counts and completion percentage."""
        return task_store.get_stats()

    @fastapi_app.get("/api/tasks", response_model=list[Task])
    def list_tasks(status: TaskStatus | None = None) -> list[Task]:
        """List tasks, optionally filtered by status."""
        return task_store.list_tasks(status=status)

    @fastapi_app.post("/api/tasks", response_model=Task, status_code=201)
    def create_task(payload: TaskCreate) -> Task:
        """Create a task from validated input."""
        return task_store.create_task(payload)

    @fastapi_app.get("/api/tasks/{task_id}", response_model=Task)
    def get_task(task_id: int) -> Task:
        """Return a task or raise a not-found error."""
        task = task_store.get_task(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return task

    @fastapi_app.patch("/api/tasks/{task_id}", response_model=Task)
    def update_task(task_id: int, payload: TaskUpdate) -> Task:
        """Partially update a task or raise a not-found error."""
        task = task_store.update_task(task_id, payload)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return task

    @fastapi_app.delete("/api/tasks/{task_id}", status_code=204, response_class=Response)
    def delete_task(task_id: int) -> Response:
        """Delete a task or raise a not-found error."""
        if not task_store.delete_task(task_id):
            raise HTTPException(status_code=404, detail="Task not found")
        return Response(status_code=204)

    return fastapi_app


app = create_app()
