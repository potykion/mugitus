"""Engine and session helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from mugitus.db.migrate import run_migrations
from mugitus.paths import database_url

SessionFactory = sessionmaker[Session]

_session_factory: SessionFactory | None = None


def _enable_sqlite_foreign_keys(dbapi_connection: object, _connection_record: object) -> None:
    cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_session_factory(
    url: str | None = None, *, db_path: Path | None = None
) -> SessionFactory:
    engine_url = url or database_url(db_path)
    engine = create_engine(engine_url, future=True)
    if engine_url.startswith("sqlite"):
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    return sessionmaker(bind=engine, expire_on_commit=False, autoflush=True)


def init_db(url: str | None = None, *, db_path: Path | None = None) -> SessionFactory:
    """Run migrations and store the global session factory."""
    global _session_factory
    engine_url = url or database_url(db_path)
    run_migrations(engine_url)
    _session_factory = create_session_factory(engine_url)
    return _session_factory


def get_session_factory() -> SessionFactory:
    if _session_factory is None:
        raise RuntimeError("Database is not initialized. Call init_db() first.")
    return _session_factory


@contextmanager
def get_session(factory: SessionFactory | None = None) -> Iterator[Session]:
    session_factory = factory or get_session_factory()
    session = session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def reset_session_factory() -> None:
    """Clear the global factory (useful in tests)."""
    global _session_factory
    _session_factory = None


__all__ = [
    "SessionFactory",
    "create_session_factory",
    "get_session",
    "get_session_factory",
    "init_db",
    "reset_session_factory",
]
