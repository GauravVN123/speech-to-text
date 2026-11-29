from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import get_session, init_db
from .models import Transcription
from .schemas import (
    TranscriptionCreate,
    TranscriptionOut,
    TranscriptionPage,
    TranscriptionUpdate,
)

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Speech to Text",
    version="1.0.0",
    description="Live transcription (English + Hindi) with a CRUD dashboard backed by a relational DB.",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _get_or_404(session: Session, transcription_id: int) -> Transcription:
    row = session.get(Transcription, transcription_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Transcription not found")
    return row


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# ---------- CRUD: transcriptions ----------


@app.get("/api/transcriptions", response_model=TranscriptionPage)
def list_transcriptions(
    q: str | None = Query(default=None, max_length=200, description="Case-insensitive text search"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> TranscriptionPage:
    criteria = []
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip().lower())}%"
        criteria.append(func.lower(Transcription.text).like(pattern, escape="\\"))

    total = session.scalar(select(func.count()).select_from(Transcription).where(*criteria))
    rows = session.scalars(
        select(Transcription)
        .where(*criteria)
        .order_by(Transcription.created_at.desc(), Transcription.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return TranscriptionPage(
        items=[TranscriptionOut.model_validate(r) for r in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@app.post("/api/transcriptions", response_model=TranscriptionOut, status_code=201)
def create_transcription(payload: TranscriptionCreate, session: Session = Depends(get_session)) -> Transcription:
    row = Transcription(**payload.model_dump())
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


@app.get("/api/transcriptions/{transcription_id}", response_model=TranscriptionOut)
def get_transcription(transcription_id: int, session: Session = Depends(get_session)) -> Transcription:
    return _get_or_404(session, transcription_id)


@app.put("/api/transcriptions/{transcription_id}", response_model=TranscriptionOut)
def update_transcription(
    transcription_id: int,
    payload: TranscriptionUpdate,
    session: Session = Depends(get_session),
) -> Transcription:
    row = _get_or_404(session, transcription_id)
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide at least one field to update")
    for field, value in changes.items():
        setattr(row, field, value)
    session.commit()
    session.refresh(row)
    return row


@app.delete("/api/transcriptions/{transcription_id}", status_code=204, response_class=Response)
def delete_transcription(transcription_id: int, session: Session = Depends(get_session)) -> Response:
    row = _get_or_404(session, transcription_id)
    session.delete(row)
    session.commit()
    return Response(status_code=204)
