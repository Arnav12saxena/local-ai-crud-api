from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Record
from app.schemas import RecordCreate, RecordResponse, RecordType, RecordUpdate

router = APIRouter(prefix="/records", tags=["Records CRUD"])


def _get_record_or_404(db: Session, record_id: int) -> Record:
    """Fetch a record by ID or raise 404."""
    record = db.get(Record, record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Record with id={record_id} was not found.",
        )
    return record


@router.get("", response_model=list[RecordResponse])
def list_records(
    record_type: RecordType | None = Query(
        default=None, description="Filter by record type (note, task, qa)."
    ),
    completed: bool | None = Query(
        default=None, description="Filter by completion status."
    ),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[Record]:
    """List persisted records ordered newest first."""
    stmt = select(Record).order_by(Record.created_at.desc(), Record.id.desc())
    if record_type is not None:
        stmt = stmt.where(Record.record_type == record_type.value)
    if completed is not None:
        stmt = stmt.where(Record.completed == completed)
    stmt = stmt.offset(skip).limit(limit)
    return list(db.scalars(stmt).all())


@router.get("/{record_id}", response_model=RecordResponse)
def get_record(record_id: int, db: Session = Depends(get_db)) -> Record:
    """Retrieve a single record by ID."""
    return _get_record_or_404(db, record_id)


@router.post("", response_model=RecordResponse, status_code=status.HTTP_201_CREATED)
def create_record(
    payload: RecordCreate, db: Session = Depends(get_db)
) -> Record:
    """Create a new note, task, or Q&A record."""
    record = Record(
        record_type=payload.record_type.value,
        title=payload.title,
        content=payload.content,
        completed=payload.completed,
        question=payload.question,
        answer=payload.answer,
        model_name=payload.model_name,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.put("/{record_id}", response_model=RecordResponse)
def update_record(
    record_id: int, payload: RecordUpdate, db: Session = Depends(get_db)
) -> Record:
    """Update fields on an existing record."""
    record = _get_record_or_404(db, record_id)
    updates = payload.model_dump(exclude_unset=True)
    if "record_type" in updates and updates["record_type"] is not None:
        updates["record_type"] = updates["record_type"].value

    for field, value in updates.items():
        setattr(record, field, value)

    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_record(record_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a record by ID."""
    record = _get_record_or_404(db, record_id)
    db.delete(record)
    db.commit()
