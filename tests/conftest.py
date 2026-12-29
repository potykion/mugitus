"""Shared pytest fixtures."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QSettings

from mugitus.db.session import SessionFactory, init_db, reset_session_factory


@pytest.fixture(autouse=True)
def isolated_qsettings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep theme/preference tests from touching the real user settings.

    ``QSettings(org, app)`` always uses NativeFormat on Windows and ignores
    ``setDefaultFormat()``, so tests must point ``theme._settings`` at IniFormat.
    """
    config_dir = tmp_path / "config"
    config_dir.mkdir()
    previous_format = QSettings.defaultFormat()
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(
        QSettings.Format.IniFormat,
        QSettings.Scope.UserScope,
        str(config_dir),
    )

    def _isolated_settings() -> QSettings:
        return QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "Mugitus",
            "Mugitus",
        )

    monkeypatch.setattr("mugitus.theme._settings", _isolated_settings)
    try:
        yield
    finally:
        QSettings.setDefaultFormat(previous_format)


@pytest.fixture
def db_factory(tmp_path: Path) -> Iterator[SessionFactory]:
    reset_session_factory()
    factory = init_db(db_path=tmp_path / "test.db")
    yield factory
    reset_session_factory()
