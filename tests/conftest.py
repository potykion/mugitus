"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from mugitus.db.session import SessionFactory, init_db, reset_session_factory


@pytest.fixture
def db_factory(tmp_path: Path) -> Iterator[SessionFactory]:
    reset_session_factory()
    factory = init_db(db_path=tmp_path / "test.db")
    yield factory
    reset_session_factory()
