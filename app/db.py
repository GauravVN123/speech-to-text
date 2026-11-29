"""Database engine and session management.

The database is selected with the DATABASE_URL environment variable:
  - sqlite:///./transcriptions.db                      (default, local dev)
  - mysql+pymysql://user:pass@host:3306/dbname          (MySQL)
  - postgresql+psycopg2://user:pass@host:5432/dbname    (PostgreSQL)

Hosted providers sometimes hand out "postgres://" URLs; those are normalised here.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


def _normalise_url(url: str) -> str:
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


DATABASE_URL = _normalise_url(os.getenv("DATABASE_URL", "sqlite:///./transcriptions.db"))

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    """Create tables if they do not exist. Schema migrations are out of scope here."""
    from . import models  # noqa: F401  (registers the models on Base.metadata)

    Base.metadata.create_all(bind=engine)


def get_session() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
