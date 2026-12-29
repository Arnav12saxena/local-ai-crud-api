from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class RecordType(str, Enum):
    """Supported record categories."""

    NOTE = "note"
    TASK = "task"
    QA = "qa"


class RecordCreate(BaseModel):
    """Payload to create a new record."""

    record_type: RecordType = RecordType.NOTE
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    completed: bool = False
    question: str | None = None
    answer: str | None = None
    model_name: str | None = Field(default=None, max_length=100)


class RecordUpdate(BaseModel):
    """Payload to update an existing record (all fields optional on PUT/PATCH)."""

    record_type: RecordType | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, min_length=1)
    completed: bool | None = None
    question: str | None = None
    answer: str | None = None
    model_name: str | None = Field(default=None, max_length=100)


class NoteIn(BaseModel):
    """Payload to create or replace a note."""

    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)


class NoteResponse(BaseModel):
    """Serialized note returned by /notes endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    created_at: datetime
    updated_at: datetime


class RecordResponse(BaseModel):
    """Serialized record returned by the API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    record_type: RecordType
    title: str
    content: str
    completed: bool
    question: str | None = None
    answer: str | None = None
    model_name: str | None = None
    created_at: datetime
    updated_at: datetime


class AIAskRequest(BaseModel):
    """Payload to ask the local Ollama model a question."""

    question: str = Field(..., min_length=1, max_length=8000)
    model: str | None = Field(
        default=None,
        max_length=100,
        description="Ollama model name (defaults to configured OLLAMA_MODEL).",
    )
    system_prompt: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional system instruction passed to the model.",
    )
    save_to_db: bool = Field(
        default=True,
        description="Whether to persist the Q&A pair in the records database.",
    )


class AIAskResponse(BaseModel):
    """Response returned by /ai/ask."""

    question: str
    answer: str
    model: str
    record_id: int | None = None
    saved: bool


class HealthResponse(BaseModel):
    """Health check response."""

    status: str
    app: str
    version: str
    database: str
    ollama_base_url: str
    default_model: str
