# Local AI-Powered CRUD API (FastAPI + Ollama + Systemd)

[![CI](https://github.com/Arnav12saxena/local-ai-crud-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Arnav12saxena/local-ai-crud-api/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**Author:** Arnav Saxena

A Python REST backend built with **FastAPI**, **SQLAlchemy (SQLite)**, and **Ollama** that stores notes/records in a persistent database, answers user queries with a local Llama model without any paid API keys, and runs continuously as a Linux `systemd` background service with `journalctl` logging.

## Project Structure

```text
local-ai-crud-api/
├── .github/workflows/ci.yml
├── app/
│   ├── __init__.py
│   ├── config.py          # Environment-based configuration
│   ├── database.py        # SQLAlchemy engine, session, and DB init
│   ├── main.py            # FastAPI entrypoint & /health endpoint
│   ├── models.py          # SQLAlchemy ORM model (Record)
│   ├── ollama_client.py   # Async HTTP client for local Ollama API
│   ├── schemas.py         # Pydantic request/response schemas
│   └── routers/
│       ├── __init__.py
│       ├── ai.py          # POST /ai/ask, GET /ai/history, GET /ai/models
│       ├── notes.py       # GET, POST, PUT, DELETE /notes
│       └── records.py     # GET, POST, PUT, DELETE /records (notes, tasks, qa)
├── deploy/
│   └── local-ai-crud.service  # Linux systemd unit file
├── screenshots/           # Verification screenshots (Ollama, /docs, /ai/ask, systemd, journalctl)
├── tests/
│   └── test_api.py        # Automated FastAPI + DB + mocked Ollama tests
├── .env.example
├── LICENSE
├── pytest.ini
├── requirements.txt
└── README.md
```

## Model Choice & Why

- **Default Model:** `llama3.2` (or `llama3.2:1b` via `OLLAMA_MODEL=llama3.2:1b` for lower-RAM laptops) running locally through **Ollama**.
- **Why:** It runs completely offline with zero paid API keys, has a compact memory footprint (~1.3–2.0 GB), and exposes a clean local HTTP API (`http://127.0.0.1:11434`) that FastAPI calls asynchronously.

## Problem Faced & How It Was Solved

1. **Graceful handling when Ollama is stopped or cold-starting:** Initial requests to `/ai/ask` can either time out while loading weights into memory or raise a connection error if `ollama serve` is down. Solved by building a dedicated async `OllamaClient` (`app/ollama_client.py`) with configurable timeouts (`OLLAMA_TIMEOUT_SECONDS=120`) and mapping connection failures to HTTP `503 Service Unavailable` with a clear diagnostic message instead of crashing the server.
2. **Test package discovery in CI:** Running `pytest` directly on Linux did not include the repository root on `sys.path`. Added `pytest.ini` with `pythonpath = .` so tests run cleanly both locally and in GitHub Actions.

## Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Check API & SQLite connectivity |
| `POST` | `/notes` | Create a note (`201`) |
| `GET` | `/notes` | List all notes |
| `GET` | `/notes/{note_id}` | Get one note (`404` if missing) |
| `PUT` | `/notes/{note_id}` | Update a note's title & content (`404` if missing) |
| `DELETE` | `/notes/{note_id}` | Delete a note (`404` if missing) |
| `GET` / `POST` / `PUT` / `DELETE` | `/records` | Unified CRUD for `note`, `task`, and `qa` records |
| `POST` | `/ai/ask` | Ask the local Llama model via Ollama and save Q&A to SQLite |
| `GET` | `/ai/history` | List saved AI Q&A history |
| `GET` | `/ai/models` | List locally installed Ollama models |

## 1. Local Setup & Running

### Install Ollama and pull a Llama model

```bash
# Linux / Ubuntu (WSL)
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &
ollama pull llama3.2:1b   # or: ollama pull llama3.2
ollama list
```

### Create a Python virtual environment and install dependencies

```bash
python3 -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
```

### Run the FastAPI server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API docs:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Example Requests

```bash
# Create a note
curl -X POST http://localhost:8000/notes \
  -H "Content-Type: application/json" \
  -d '{"title": "Systemd Notes", "content": "Verify auto-restart with SIGKILL"}'

# Ask the local Llama model (saves Q&A to SQLite)
curl -X POST http://localhost:8000/ai/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Explain systemd journalctl in two sentences."}'

# View saved Q&A history
curl http://localhost:8000/ai/history
```

## 2. Running Tests

```bash
pytest -v
```

## 3. Linux Background Service (`systemd`)

1. Copy the project to your Linux directory (e.g. `/opt/local-ai-crud-api` or `~/local-ai-crud-api`), set up `.venv`, install `requirements.txt`, and create `.env`.
2. Update `User`, `Group`, `WorkingDirectory`, `EnvironmentFile`, and `ExecStart` in `deploy/local-ai-crud.service` to match your Linux username and path.
3. Install, enable, and start the service:

```bash
sudo cp deploy/local-ai-crud.service /etc/systemd/system/local-ai-crud.service
sudo systemctl daemon-reload
sudo systemctl enable --now local-ai-crud
sudo systemctl status local-ai-crud
```

4. Verify auto-restart and `journalctl` logs:

```bash
sudo systemctl kill -s SIGKILL local-ai-crud
sleep 5
sudo systemctl status local-ai-crud
sudo journalctl -u local-ai-crud -n 30 --no-pager
```

## 4. Verification Screenshots

### 1. Local Ollama Model (`ollama list` & `/api/generate`)
![Ollama list and model generation](screenshots/1-ollama-test.png)

### 2. FastAPI Swagger UI — CRUD (`POST /notes` → `201`)
![Swagger UI POST /notes response](screenshots/2-swagger-crud.png)

### 3. Local AI Endpoint & Database Persistence (`/ai/ask` & `/ai/history`)
![POST /ai/ask local Llama response](screenshots/3a-ai-ask.png)
![GET /ai/history persisted Q&A record](screenshots/3-ai-ask-history.png)

### 4. `systemd` Service Status & Auto-Restart After `SIGKILL`
Verified automatic restart from Main PID `2584` to `2641` (`active (running)`, `enabled`):
![systemd status after SIGKILL restart](screenshots/4-systemd-restart.png)

### 5. `journalctl` Service Request Logs
Verified live HTTP request logs (`GET /notes`, `GET /health`) and restart lifecycle in `journalctl`:
![journalctl logs showing API requests](screenshots/5-journalctl-logs.png)
