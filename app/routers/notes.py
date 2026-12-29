from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Record
from app.schemas import NoteIn, NoteResponse, RecordType

router = APIRouter(prefix="/notes", tags=["Notes CRUD"])


def _get_note_or_404(db: Session, note_id: int) -> Record:
    """Fetch a note record by ID or raise 404."""
    stmt = select(Record).where(
        Record.id == note_id,
        Record.record_type == RecordType.NOTE.value,
    )
    note = db.scalar(stmt)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    return note


@router.get("", response_model=list[NoteResponse])
def list_notes(db: Session = Depends(get_db)) -> list[Record]:
    """Return all saved notes."""
    stmt = (
        select(Record)
        .where(Record.record_type == RecordType.NOTE.value)
        .order_by(Record.created_at.desc(), Record.id.desc())
    )
    return list(db.scalars(stmt).all())


@router.get("/{note_id}", response_model=NoteResponse)
def get_note(note_id: int, db: Session = Depends(get_db)) -> Record:
    """Return one note by ID, or 404 if not found."""
    return _get_note_or_404(db, note_id)


@router.post("", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def create_note(data: NoteIn, db: Session = Depends(get_db)) -> Record:
    """Create a new note."""
    note = Record(
        record_type=RecordType.NOTE.value,
        title=data.title,
        content=data.content,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.put("/{note_id}", response_model=NoteResponse)
def update_note(
    note_id: int, data: NoteIn, db: Session = Depends(get_db)
) -> Record:
    """Replace the title and content of an existing note."""
    note = _get_note_or_404(db, note_id)
    note.title = data.title
    note.content = data.content
    db.commit()
    db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, db: Session = Depends(get_db)) -> None:
    """Delete a note by ID."""
    note = _get_note_or_404(db, note_id)
    db.delete(note)
    db.commit()
