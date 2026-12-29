# Local AI-Powered CRUD API (FastAPI + Ollama + Systemd)

[![CI](https://github.com/Arnav12saxena/local-ai-crud-api/actions/workflows/ci.yml/badge.svg)](https://github.com/Arnav12saxena/local-ai-crud-api/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A Python backend built with **FastAPI**, **SQLAlchemy (SQLite)**, and **Ollama** that manages notes/tasks/Q&A records, answers questions using a local Llama model with zero paid API keys, and runs continuously as a Linux `systemd` background service.

## Project Structure

```text
local-ai-crud-api/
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
│       └── records.py     # GET, POST, PUT, DELETE /records
├── deploy/
│   └── local-ai-crud.service  # Linux systemd unit file
├── tests/
│   └── test_api.py        # Automated FastAPI + DB + mocked Ollama tests
├── .env.example
├── requirements.txt
└── README.md
```

## 1. Local Setup & Running

### Install Ollama and pull a Llama model

```bash
# Linux
curl -fsSL https://ollama.com/install.sh | sh
ollama serve &
ollama pull llama3.2
```

> On Windows or macOS, install Ollama from [ollama.com](https://ollama.com), start it, and run `ollama pull llama3.2`.

### Create a Python virtual environment and install dependencies

```bash
python -m venv .venv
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

Interactive API docs are available at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 2. API Endpoints

### CRUD (`/records`)
- `GET /records` — List records (optional query params: `record_type=note|task|qa`, `completed=true|false`, `skip`, `limit`)
- `GET /records/{id}` — Get a single record
- `POST /records` — Create a note, task, or Q&A record
- `PUT /records/{id}` — Update an existing record
- `DELETE /records/{id}` — Delete a record

Example:

```bash
# Create a task
curl -X POST http://localhost:8000/records \
  -H "Content-Type: application/json" \
  -d '{"record_type": "task", "title": "Configure systemd", "content": "Deploy FastAPI service"}'

# List all records
curl http://localhost:8000/records

# Update a record
curl -X PUT http://localhost:8000/records/1 \
  -H "Content-Type: application/json" \
  -d '{"completed": true}'

# Delete a record
curl -X DELETE http://localhost:8000/records/1
```

### Local AI (`/ai`)
- `POST /ai/ask` — Sends a question to your local Ollama Llama model, returns the answer, and saves the Q&A pair to SQLite (`save_to_db=true` by default).
- `GET /ai/history` — Lists saved Q&A records.
- `GET /ai/models` — Lists locally installed Ollama models.

Example:

```bash
curl -X POST http://localhost:8000/ai/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "Explain systemd journalctl in two sentences."}'
```

## 3. Running Tests

```bash
pytest -v
```

## 4. Linux Background Service (`systemd`)

1. Copy the project to `/opt/local-ai-crud-api` (or adjust paths in `deploy/local-ai-crud.service`), create `.venv`, install `requirements.txt`, and create `.env`.
2. Edit `User`, `Group`, `WorkingDirectory`, `EnvironmentFile`, and `ExecStart` in `deploy/local-ai-crud.service` to match your server user and directory.
3. Install and start the service:

```bash
sudo cp deploy/local-ai-crud.service /etc/systemd/system/local-ai-crud.service
sudo systemctl daemon-reload
sudo systemctl enable --now local-ai-crud
```

4. Manage and inspect logs:

```bash
# Check service status
sudo systemctl status local-ai-crud

# Restart or stop the service
sudo systemctl restart local-ai-crud
sudo systemctl stop local-ai-crud

# Stream live logs from journalctl
sudo journalctl -u local-ai-crud -f

# View recent logs (last 100 lines)
sudo journalctl -u local-ai-crud -n 100 --no-pager
```
