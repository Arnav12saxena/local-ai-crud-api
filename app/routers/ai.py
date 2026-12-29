from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import Record
from app.ollama_client import (
    OllamaClient,
    OllamaConnectionError,
    OllamaResponseError,
)
from app.schemas import AIAskRequest, AIAskResponse, RecordResponse, RecordType

router = APIRouter(prefix="/ai", tags=["Local AI (Ollama)"])


def get_ollama_client(settings: Settings = Depends(get_settings)) -> OllamaClient:
    """Provide an OllamaClient configured from application settings."""
    return OllamaClient(
        base_url=settings.ollama_base_url,
        timeout_seconds=settings.ollama_timeout_seconds,
    )


def _build_qa_title(question: str, max_length: int = 120) -> str:
    """Build a concise record title from a user question."""
    collapsed = " ".join(question.split())
    if len(collapsed) <= max_length:
        return collapsed
    return collapsed[: max_length - 3].rstrip() + "..."


@router.post("/ask", response_model=AIAskResponse)
async def ask_ai(
    payload: AIAskRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    ollama: OllamaClient = Depends(get_ollama_client),
) -> AIAskResponse:
    """Send a question to the local Llama model via Ollama and save the Q&A."""
    model_name = payload.model or settings.ollama_model

    try:
        answer = await ollama.ask(
            question=payload.question,
            model=model_name,
            system_prompt=payload.system_prompt,
        )
    except OllamaConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except OllamaResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    record_id: int | None = None
    if payload.save_to_db:
        record = Record(
            record_type=RecordType.QA.value,
            title=_build_qa_title(payload.question),
            content=answer,
            completed=True,
            question=payload.question,
            answer=answer,
            model_name=model_name,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
        record_id = record.id

    return AIAskResponse(
        question=payload.question,
        answer=answer,
        model=model_name,
        record_id=record_id,
        saved=payload.save_to_db,
    )


@router.get("/history", response_model=list[RecordResponse])
def get_qa_history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[Record]:
    """Return saved AI Q&A records ordered newest first."""
    stmt = (
        select(Record)
        .where(Record.record_type == RecordType.QA.value)
        .order_by(Record.created_at.desc(), Record.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


@router.get("/models", response_model=dict[str, list[str]])
async def list_local_models(
    ollama: OllamaClient = Depends(get_ollama_client),
) -> dict[str, list[str]]:
    """List models currently pulled in the local Ollama instance."""
    try:
        models = await ollama.list_models()
    except OllamaConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except OllamaResponseError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    return {"models": models}
