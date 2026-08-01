"""Async SQLAlchemy engine, session factory, and declarative base."""

from __future__ import annotations

from datetime import datetime, timezone
from collections.abc import AsyncIterator

from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from .config import settings


def utcnow() -> datetime:
    """Naive UTC timestamp — used consistently so comparisons work on both
    SQLite (which drops tzinfo) and Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


def _normalize_db_url(raw_url: str) -> tuple[URL, dict]:
    """Return a SQLAlchemy URL and driver ``connect_args`` for ``raw_url``.

    Handles the gap between libpq/psycopg2-style connection strings (which
    providers like Neon hand out) and the async ``asyncpg`` driver:

    * ``postgres://`` / ``postgresql://`` are rewritten to
      ``postgresql+asyncpg://`` so the async driver is used.
    * asyncpg does **not** understand libpq query params such as ``sslmode``
      or ``channel_binding`` — they raise ``TypeError: unexpected keyword``.
      We strip them and translate the TLS requirement into asyncpg's own
      ``ssl`` connect arg. Neon mandates TLS, so we default to ``ssl="require"``
      whenever the mode isn't explicitly ``disable``.
    """
    # Neon/Heroku sometimes emit the legacy ``postgres://`` scheme.
    if raw_url.startswith("postgres://"):
        raw_url = "postgresql://" + raw_url[len("postgres://"):]

    url = make_url(raw_url)
    backend = url.get_backend_name()

    if backend == "sqlite":
        # SQLite needs check_same_thread disabled for the async driver.
        return url, {"check_same_thread": False}

    if backend == "postgresql":
        if url.get_driver_name() != "asyncpg":
            url = url.set(drivername="postgresql+asyncpg")

        query = dict(url.query)
        sslmode = query.pop("sslmode", None)
        query.pop("channel_binding", None)  # libpq-only; asyncpg rejects it
        url = url.set(query=query)

        connect_args: dict = {}
        if sslmode != "disable":
            # asyncpg accepts the libpq mode strings; default to TLS for Neon.
            connect_args["ssl"] = sslmode or "require"
        return url, connect_args

    return url, {}


_db_url, _connect_args = _normalize_db_url(settings.database_url)

engine = create_async_engine(_db_url, future=True, connect_args=_connect_args)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_db() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def create_all() -> None:
    """Create tables if they do not exist. Production should use Alembic."""
    from . import models  # noqa: F401  (ensure models are registered)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
