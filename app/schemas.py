from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_TEXT_LENGTH = 20_000


class TranscriptionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT_LENGTH)
    language: str | None = Field(default=None, max_length=32)
    source: str = Field(default="browser", max_length=32)
    duration_seconds: float | None = Field(default=None, ge=0)

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text must not be blank")
        return value


class TranscriptionUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=MAX_TEXT_LENGTH)
    language: str | None = Field(default=None, max_length=32)
    duration_seconds: float | None = Field(default=None, ge=0)

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("text must not be blank")
        return value


class TranscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    language: str | None
    source: str
    duration_seconds: float | None
    created_at: datetime
    updated_at: datetime


class TranscriptionPage(BaseModel):
    items: list[TranscriptionOut]
    total: int
    limit: int
    offset: int
