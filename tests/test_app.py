from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QLabel, QPushButton

from mugitus import __version__
from mugitus.app import MainWindow, create_app
from mugitus.db.session import SessionFactory
from mugitus.db.store import add_repository, list_repositories
from mugitus.dwm import hex_to_colorref
from mugitus.gitops.service import RepoStatus


def test_version() -> None:
    assert __version__ == "0.1.0"


def test_hex_to_colorref() -> None:
    assert hex_to_colorref("#eef2f6") == 0x00F6F2EE
    assert hex_to_colorref("#0f172a") == 0x002A170F


def test_main_window_empty_state(qtbot, db_factory: SessionFactory) -> None:  # type: ignore[no-untyped-def]
    window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    empty = window.findChild(QLabel, "emptyLabel")
    assert isinstance(empty, QLabel)
    assert not empty.isHidden()
    assert window.windowTitle() == "Mugitus"
    assert window.findChild(QPushButton, "addRepoButton") is not None
    assert window.findChild(QPushButton, "checkUpdatesButton") is not None


def test_create_app_with_temp_db(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    _app, window = create_app([], db_path=tmp_path / "app.db")
    qtbot.addWidget(window)
    assert window.findChild(QLabel, "emptyLabel") is not None


def test_add_repository_via_dialog(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "demo-repo"
    repo_dir.mkdir()

    window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    with (
        patch("mugitus.app.QFileDialog.getExistingDirectory", return_value=str(repo_dir)),
        patch("mugitus.app.is_git_repo", return_value=True),
        patch.object(window, "_start_status_check"),
    ):
        window._on_add_repository()

    assert not window.empty_label.isVisible()
    assert len(window._rows) == 1
    with window._session_factory() as session:
        repos = list_repositories(session)
        assert len(repos) == 1
        assert repos[0].name == "demo-repo"


def test_status_updates_counts(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "counts-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    status = RepoStatus(ahead=3, behind=2, changed=4, branch="main", upstream="origin/main")
    window._on_status_ready(repo_id, status)

    row = window._rows[repo_id]
    assert row.push_button.text() == "Push  ↑ 3"
    assert row.pull_button.text() == "Pull  ↓ 2"
    assert row.changes_label.text() == "4 uncommitted files"
    assert row.check_button.text() == "Check"

    with patch.object(window, "_start_status_check") as start_check:
        window._on_check_one(repo_id)
        start_check.assert_called_once()
        assert row.pull_button.isEnabled() is False
