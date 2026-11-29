from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Transcription(Base):
    """One saved speech-to-text result."""

    __tablename__ = "transcriptions"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # Free-form language tag such as "en-IN", "hi-IN" or "hi-IN+en-IN" for mixed speech.
    language: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # Where the text came from, e.g. "browser" (Web Speech API) or "whisper" (self-hosted).
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="browser")
    duration_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
