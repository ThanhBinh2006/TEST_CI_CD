"""Comprehensive API and in-memory storage tests for TaskFlow."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.main import create_app
from app.models import Task, TaskCreate, TaskPriority, TaskStatus, TaskUpdate
from app.store import TaskStore


@pytest.fixture
def store() -> TaskStore:
    """Return an isolated, empty task store."""
    return TaskStore()


@pytest.fixture
def client(store: TaskStore) -> Iterator[TestClient]:
    """Provide a client without demo tasks."""
    with TestClient(create_app(store=store, seed_demo=False)) as test_client:
        yield test_client


@pytest.fixture
def seeded_client() -> Iterator[TestClient]:
    """Provide an isolated client populated with demo tasks."""
    with TestClient(create_app(seed_demo=True)) as test_client:
        yield test_client


def test_health_defaults(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Health reports default deployment metadata when variables are absent."""
    monkeypatch.delenv("APP_VERSION", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "app": "TaskFlow",
        "version": "1.0.0",
        "environment": "development",
    }


def test_health_environment(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Health reads deployment metadata from environment variables."""
    monkeypatch.setenv("APP_VERSION", "2.5.1")
    monkeypatch.setenv("APP_ENV", "production")

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "app": "TaskFlow",
        "version": "2.5.1",
        "environment": "production",
    }


def test_index_serves_html(client: TestClient) -> None:
    """The project frontend is served as HTML."""
    response = client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "TaskFlow" in response.text


@pytest.mark.parametrize("directory_exists", [False, True])
def test_index_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    directory_exists: bool,
) -> None:
    """Missing frontend files produce the JSON greeting."""
    static_dir = tmp_path / "static"
    if directory_exists:
        static_dir.mkdir()
    monkeypatch.setattr(main_module, "STATIC_DIR", static_dir)

    with TestClient(create_app(seed_demo=False)) as fallback_client:
        response = fallback_client.get("/")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"message": "TaskFlow API is running. Visit /docs"}


def test_seeded_tasks_and_idempotency(seeded_client: TestClient) -> None:
    """Demo seeding creates three distinct statuses and is idempotent."""
    response = seeded_client.get("/api/tasks")

    assert response.status_code == 200
    tasks = response.json()
    assert len(tasks) == 3
    assert [task["id"] for task in tasks] == [3, 2, 1]
    assert sorted(task["status"] for task in tasks) == sorted(status.value for status in TaskStatus)

    stats_response = seeded_client.get("/api/stats")
    assert stats_response.status_code == 200
    assert stats_response.json() == {
        "total": 3,
        "todo": 1,
        "in_progress": 1,
        "done": 1,
        "completion_rate": 33.3,
    }

    seeded_client.app.state.store.seed_demo_data()

    assert seeded_client.get("/api/tasks").json() == tasks
    assert seeded_client.get("/api/stats").json() == stats_response.json()


def test_empty_stats(client: TestClient) -> None:
    """An empty application reports zero tasks and zero completion."""
    response = client.get("/api/stats")

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "todo": 0,
        "in_progress": 0,
        "done": 0,
        "completion_rate": 0.0,
    }
    assert client.get("/api/tasks").json() == []


def test_create_task_strips_whitespace(client: TestClient) -> None:
    """Creation normalizes text and initializes status and UTC timestamps."""
    response = client.post(
        "/api/tasks",
        json={
            "title": "  Implement API \n",
            "description": "\t Add task endpoints  ",
            "priority": TaskPriority.HIGH.value,
        },
    )

    assert response.status_code == 201
    task = Task.model_validate(response.json())
    assert task.id == 1
    assert task.title == "Implement API"
    assert task.description == "Add task endpoints"
    assert task.status == TaskStatus.TODO
    assert task.priority == TaskPriority.HIGH
    assert task.created_at == task.updated_at
    assert task.created_at.utcoffset() == timedelta(0)


def test_create_task_defaults(client: TestClient) -> None:
    """Omitted optional creation fields receive their defaults."""
    response = client.post("/api/tasks", json={"title": "Default task"})

    assert response.status_code == 201
    task = response.json()
    assert task["description"] == ""
    assert task["priority"] == TaskPriority.MEDIUM.value
    assert task["status"] == TaskStatus.TODO.value


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": " \t\n "},
        {"title": "x" * 121},
        {"title": "Valid", "priority": "urgent"},
        {"title": "Valid", "description": "x" * 501},
    ],
)
def test_create_task_rejects_invalid_input(
    client: TestClient,
    payload: dict[str, str],
) -> None:
    """Invalid creation input returns validation errors without inserting tasks."""
    response = client.post("/api/tasks", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"]
    assert client.get("/api/tasks").json() == []


def test_list_tasks_order_and_status_filter(client: TestClient) -> None:
    """Listing sorts by descending identifier and filters every supported status."""
    for status in TaskStatus:
        response = client.post("/api/tasks", json={"title": f"Task {status.value}"})
        assert response.status_code == 201
        task_id = response.json()["id"]
        response = client.patch(
            f"/api/tasks/{task_id}",
            json={"status": status.value},
        )
        assert response.status_code == 200

    response = client.get("/api/tasks")

    assert response.status_code == 200
    assert [task["id"] for task in response.json()] == [3, 2, 1]

    for task_id, status in enumerate(TaskStatus, start=1):
        response = client.get("/api/tasks", params={"status": status.value})
        assert response.status_code == 200
        assert [task["id"] for task in response.json()] == [task_id]
        assert all(task["status"] == status.value for task in response.json())


def test_get_task(client: TestClient) -> None:
    """An existing task is returned unchanged."""
    created = client.post("/api/tasks", json={"title": "Find me"}).json()

    response = client.get(f"/api/tasks/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
def test_unknown_task_returns_404(client: TestClient, method: str) -> None:
    """Reading, updating, or deleting an unknown task returns the same error."""
    if method == "patch":
        response = client.patch("/api/tasks/999", json={"title": "Missing"})
    else:
        response = client.request(method, "/api/tasks/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_patch_task_updates_fields_and_timestamp(client: TestClient) -> None:
    """Partial updates retain omitted fields and advance the update timestamp."""
    created_at = datetime(2026, 1, 1, tzinfo=UTC)
    updated_at = created_at + timedelta(seconds=1)

    with patch("app.store.datetime") as mocked_datetime:
        mocked_datetime.now.side_effect = [created_at, updated_at]
        created_response = client.post(
            "/api/tasks",
            json={"title": "Original", "description": "Preserved"},
        )
        assert created_response.status_code == 201
        created = Task.model_validate(created_response.json())

        response = client.patch(
            f"/api/tasks/{created.id}",
            json={
                "title": "  Updated  ",
                "status": TaskStatus.IN_PROGRESS.value,
                "priority": TaskPriority.LOW.value,
            },
        )

    assert response.status_code == 200
    updated = Task.model_validate(response.json())
    assert updated.id == created.id
    assert updated.title == "Updated"
    assert updated.description == created.description
    assert updated.status == TaskStatus.IN_PROGRESS
    assert updated.priority == TaskPriority.LOW
    assert updated.created_at == created_at
    assert updated.updated_at == updated_at
    assert updated.updated_at > created.updated_at
    assert client.get(f"/api/tasks/{created.id}").json() == response.json()


def test_patch_description_can_be_cleared(client: TestClient) -> None:
    """A whitespace description is normalized to an empty string."""
    created = client.post(
        "/api/tasks",
        json={"title": "Task", "description": "Remove this"},
    ).json()

    response = client.patch(
        f"/api/tasks/{created['id']}",
        json={"description": " \t "},
    )

    assert response.status_code == 200
    assert response.json()["description"] == ""
    assert response.json()["title"] == "Task"


@pytest.mark.parametrize("payload", [{}, {"title": None, "status": None}])
def test_patch_ignores_unset_and_null_fields(
    client: TestClient,
    payload: dict[str, None],
) -> None:
    """Empty updates and explicit null values preserve task data."""
    created = client.post("/api/tasks", json={"title": "Preserved"}).json()

    response = client.patch(f"/api/tasks/{created['id']}", json=payload)

    assert response.status_code == 200
    updated = response.json()
    for field in ("id", "title", "description", "status", "priority", "created_at"):
        assert updated[field] == created[field]


@pytest.mark.parametrize(
    "payload",
    [
        {"title": " "},
        {"title": "x" * 121},
        {"description": "x" * 501},
        {"status": "invalid"},
        {"priority": "urgent"},
    ],
)
def test_patch_rejects_invalid_input(
    client: TestClient,
    payload: dict[str, str],
) -> None:
    """Invalid updates leave the stored task unchanged."""
    created = client.post("/api/tasks", json={"title": "Unchanged"}).json()

    response = client.patch(f"/api/tasks/{created['id']}", json=payload)

    assert response.status_code == 422
    assert client.get(f"/api/tasks/{created['id']}").json() == created


def test_delete_task(client: TestClient) -> None:
    """Deletion removes a task and repeated deletion returns not found."""
    created = client.post("/api/tasks", json={"title": "Delete me"}).json()
    task_url = f"/api/tasks/{created['id']}"

    response = client.delete(task_url)

    assert response.status_code == 204
    assert response.content == b""
    assert client.get(task_url).status_code == 404
    assert client.get("/api/tasks").json() == []
    assert client.get("/api/stats").json()["total"] == 0

    response = client.delete(task_url)
    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


def test_store_reset_restarts_identifiers(store: TaskStore) -> None:
    """Reset removes every task and restarts identifier allocation at one."""
    store.seed_demo_data()
    assert len(store.list_tasks()) == 3

    store.reset()

    assert store.list_tasks() == []
    assert store.get_task(1) is None
    assert store.get_stats().total == 0
    assert store.get_stats().completion_rate == 0.0
    assert store.create_task(TaskCreate(title="After reset")).id == 1


def test_store_returns_independent_copies(store: TaskStore) -> None:
    """Mutating returned models never changes the stored task."""
    created = store.create_task(TaskCreate(title="Stored"))
    created.title = "Changed create result"

    fetched = store.get_task(created.id)
    assert fetched is not None
    assert fetched.title == "Stored"
    fetched.title = "Changed get result"

    listed = store.list_tasks()
    assert listed[0].title == "Stored"
    listed[0].title = "Changed list result"

    updated = store.update_task(created.id, TaskUpdate(title="Updated"))
    assert updated is not None
    updated.title = "Changed update result"

    persisted = store.get_task(created.id)
    assert persisted is not None
    assert persisted.title == "Updated"
