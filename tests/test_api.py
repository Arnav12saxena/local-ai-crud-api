from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base, get_db
from app.main import app
from app.ollama_client import OllamaConnectionError, OllamaResponseError
from app.routers.ai import get_ollama_client


class FakeOllamaClient:
    """In-memory fake Ollama client for deterministic tests."""

    def __init__(self, reply: str = "Mocked Llama response", fail_mode: str | None = None):
        self.reply = reply
        self.fail_mode = fail_mode
        self.calls: list[dict] = []

    async def ask(
        self,
        question: str,
        model: str,
        system_prompt: str | None = None,
    ) -> str:
        self.calls.append(
            {"question": question, "model": model, "system_prompt": system_prompt}
        )
        if self.fail_mode == "connection":
            raise OllamaConnectionError("Ollama unreachable")
        if self.fail_mode == "response":
            raise OllamaResponseError("Model not found")
        return self.reply

    async def list_models(self) -> list[str]:
        if self.fail_mode == "connection":
            raise OllamaConnectionError("Ollama unreachable")
        return ["llama3.2:latest", "mistral:latest"]


@pytest.fixture()
def client(tmp_path: Path) -> Generator[tuple[TestClient, FakeOllamaClient], None, None]:
    """Provide a TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=test_engine
    )
    Base.metadata.create_all(bind=test_engine)

    fake_ollama = FakeOllamaClient()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_ollama_client] = lambda: fake_ollama

    with TestClient(app) as test_client:
        yield test_client, fake_ollama

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_health_check(client: tuple[TestClient, FakeOllamaClient]) -> None:
    test_client, _ = client
    resp = test_client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"


def test_notes_crud_lifecycle(client: tuple[TestClient, FakeOllamaClient]) -> None:
    test_client, _ = client

    create_resp = test_client.post(
        "/notes",
        json={"title": "First Note", "content": "Stored in SQLite"},
    )
    assert create_resp.status_code == 201
    note = create_resp.json()
    assert note["title"] == "First Note"

    list_resp = test_client.get("/notes")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = test_client.get(f"/notes/{note['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["content"] == "Stored in SQLite"

    put_resp = test_client.put(
        f"/notes/{note['id']}",
        json={"title": "Updated Note", "content": "Updated content"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["title"] == "Updated Note"
    assert put_resp.json()["content"] == "Updated content"

    del_resp = test_client.delete(f"/notes/{note['id']}")
    assert del_resp.status_code == 204

    missing_resp = test_client.get(f"/notes/{note['id']}")
    assert missing_resp.status_code == 404


def test_records_crud_lifecycle(client: tuple[TestClient, FakeOllamaClient]) -> None:
    test_client, _ = client

    # Create a note and a task
    note_resp = test_client.post(
        "/records",
        json={
            "record_type": "note",
            "title": "Architecture Note",
            "content": "FastAPI + SQLite + Ollama",
        },
    )
    assert note_resp.status_code == 201
    note = note_resp.json()
    assert note["record_type"] == "note"
    assert note["completed"] is False

    task_resp = test_client.post(
        "/records",
        json={
            "record_type": "task",
            "title": "Enable systemd unit",
            "content": "Run systemctl enable --now local-ai-crud",
            "completed": False,
        },
    )
    assert task_resp.status_code == 201
    task = task_resp.json()

    # List & filter
    all_resp = test_client.get("/records")
    assert all_resp.status_code == 200
    assert len(all_resp.json()) == 2

    tasks_only = test_client.get("/records?record_type=task")
    assert tasks_only.status_code == 200
    assert [r["id"] for r in tasks_only.json()] == [task["id"]]

    # Get single
    get_resp = test_client.get(f"/records/{task['id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["title"] == "Enable systemd unit"

    # Update via PUT
    put_resp = test_client.put(
        f"/records/{task['id']}",
        json={"completed": True, "title": "Systemd unit enabled"},
    )
    assert put_resp.status_code == 200
    updated = put_resp.json()
    assert updated["completed"] is True
    assert updated["title"] == "Systemd unit enabled"

    # Delete and confirm 404
    del_resp = test_client.delete(f"/records/{task['id']}")
    assert del_resp.status_code == 204

    missing_resp = test_client.get(f"/records/{task['id']}")
    assert missing_resp.status_code == 404


def test_ai_ask_saves_to_db_and_history(
    client: tuple[TestClient, FakeOllamaClient]
) -> None:
    test_client, fake_ollama = client

    ask_resp = test_client.post(
        "/ai/ask",
        json={
            "question": "What does journalctl -u local-ai-crud -f do?",
            "system_prompt": "Answer concisely.",
        },
    )
    assert ask_resp.status_code == 200
    data = ask_resp.json()
    assert data["answer"] == "Mocked Llama response"
    assert data["saved"] is True
    assert isinstance(data["record_id"], int)
    assert len(fake_ollama.calls) == 1
    assert fake_ollama.calls[0]["system_prompt"] == "Answer concisely."

    # Verify persisted in /ai/history and /records
    history_resp = test_client.get("/ai/history")
    assert history_resp.status_code == 200
    history = history_resp.json()
    assert len(history) == 1
    assert history[0]["id"] == data["record_id"]
    assert history[0]["record_type"] == "qa"
    assert history[0]["question"] == "What does journalctl -u local-ai-crud -f do?"
    assert history[0]["answer"] == "Mocked Llama response"


def test_ai_ask_without_saving(
    client: tuple[TestClient, FakeOllamaClient]
) -> None:
    test_client, _ = client

    resp = test_client.post(
        "/ai/ask",
        json={"question": "Quick question", "save_to_db": False},
    )
    assert resp.status_code == 200
    assert resp.json()["saved"] is False
    assert resp.json()["record_id"] is None
    assert test_client.get("/ai/history").json() == []


def test_ai_error_handling_and_models(
    client: tuple[TestClient, FakeOllamaClient]
) -> None:
    test_client, fake_ollama = client

    models_resp = test_client.get("/ai/models")
    assert models_resp.status_code == 200
    assert models_resp.json() == {"models": ["llama3.2:latest", "mistral:latest"]}

    fake_ollama.fail_mode = "connection"
    conn_err = test_client.post("/ai/ask", json={"question": "Hello?"})
    assert conn_err.status_code == 503

    fake_ollama.fail_mode = "response"
    bad_gw = test_client.post("/ai/ask", json={"question": "Hello?"})
    assert bad_gw.status_code == 502


def test_ollama_client_payload_and_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    import httpx
    from app.ollama_client import OllamaClient

    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["method"] = request.method
        if request.url.path == "/api/chat":
            return httpx.Response(
                200,
                json={"message": {"role": "assistant", "content": " Local reply "}},
            )
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={"models": [{"name": "llama3.2:latest"}]},
            )
        return httpx.Response(404, text="not found")

    transport = httpx.MockTransport(handler)
    orig_async_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_async_client(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", patched_client)

    client = OllamaClient(base_url="http://127.0.0.1:11434/")
    reply = asyncio.run(
        client.ask(question="Hi", model="llama3.2", system_prompt="Be brief.")
    )
    assert reply == "Local reply"
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"

    models = asyncio.run(client.list_models())
    assert models == ["llama3.2:latest"]

