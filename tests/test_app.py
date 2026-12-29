from __future__ import annotations

import tomllib
from pathlib import Path
from unittest.mock import MagicMock, patch

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QListWidgetItem, QMessageBox, QPushButton

from mugitus import __version__
from mugitus.app import MainWindow, create_app
from mugitus.db.session import SessionFactory
from mugitus.db.store import add_repository, list_repositories
from mugitus.dwm import hex_to_colorref
from mugitus.gitops.service import GitResult, RepoStatus
from mugitus.theme import LIGHT_PALETTE, active_palette, build_stylesheet, load_theme_mode


def test_version() -> None:
    parts = __version__.split(".")
    assert len(parts) == 3
    assert all(part.isdigit() for part in parts)
    pyproject = tomllib.loads(
        (Path(__file__).parent.parent / "pyproject.toml").read_text(encoding="utf-8")
    )
    base_parts = str(pyproject["project"]["version"]).split(".")
    assert parts[:2] == base_parts[:2]


def test_hex_to_colorref() -> None:
    assert hex_to_colorref("#eef2f6") == 0x00F6F2EE
    assert hex_to_colorref("#0f172a") == 0x002A170F


def test_main_window_empty_state(qtbot, db_factory: SessionFactory) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    empty = window.findChild(QLabel, "emptyLabel")
    assert isinstance(empty, QLabel)
    assert not empty.isHidden()
    assert window.windowTitle() == f"Mugitus v{__version__}"
    assert window.brand_subtitle.text().endswith(f"v{__version__}")
    version_label = window.findChild(QLabel, "versionLabel")
    assert isinstance(version_label, QLabel)
    assert version_label.text() == f"v{__version__}"
    assert window.about_action.text() == "About Mugitus"
    assert window.findChild(QPushButton, "addRepoButton") is not None
    assert window.findChild(QPushButton, "checkUpdatesButton") is not None
    assert window.findChild(QPushButton, "updateAllButton") is not None
    assert window.update_all_button.isEnabled() is False
    assert window._local_poll_timer.isActive()
    assert window._local_poll_timer.interval() == 30_000


def test_create_app_with_temp_db(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        app, window = create_app([], db_path=tmp_path / "app.db")
    qtbot.addWidget(window)
    assert window.findChild(QLabel, "emptyLabel") is not None
    assert app.styleSheet()
    assert active_palette().is_dark is True
    assert app.styleSheet() == build_stylesheet(active_palette())
    # Offscreen / headless Qt often keeps ColorScheme.Unknown even after setColorScheme.
    scheme = app.styleHints().colorScheme()
    assert scheme in {Qt.ColorScheme.Dark, Qt.ColorScheme.Unknown}


def test_theme_menu_switches_and_persists(qtbot, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        app, window = create_app([], db_path=tmp_path / "app.db")
    qtbot.addWidget(window)

    def current_mode() -> str:
        return window._theme_mode

    assert current_mode() == "dark"
    assert window.theme_dark_action.isChecked()
    assert window.theme_light_action.isCheckable()
    assert window.theme_system_action.isCheckable()

    window.theme_light_action.trigger()
    assert current_mode() == "light"
    assert window.theme_light_action.isChecked()
    assert not window.theme_dark_action.isChecked()
    assert active_palette().is_dark is False
    assert app.styleSheet() == build_stylesheet(LIGHT_PALETTE)
    assert load_theme_mode() == "light"
    assert window.statusBar().currentMessage() == "Theme: Light"

    window.theme_system_action.trigger()
    assert current_mode() == "system"
    assert window.theme_system_action.isChecked()
    assert load_theme_mode() == "system"

    window.theme_dark_action.trigger()
    assert current_mode() == "dark"
    assert active_palette().is_dark is True
    assert load_theme_mode() == "dark"


def test_add_repository_via_dialog(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "demo-repo"
    repo_dir.mkdir()

    with patch.object(MainWindow, "_on_check_updates"):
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

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    status = RepoStatus(ahead=3, behind=2, changed=4, branch="main", upstream="origin/main")
    window._on_status_ready(repo_id, status)

    row = window._rows[repo_id]
    assert row.push_button.text() == "Push ↑ 3"
    assert row.pull_button.text() == "Pull ↓ 2"
    assert row.changes_button.text() == "4 changes"
    assert not row.changes_button.isHidden()
    assert row.check_button.text() == "Check"

    with patch.object(window, "_start_status_check") as start_check:
        window._on_check_one(repo_id)
        start_check.assert_called_once()
        assert row.is_busy is True
        assert row.pull_button.isEnabled() is False
        assert row.check_button.isEnabled() is True
        assert row.check_button.icon().isNull() is False
        assert window._check_spinner.busy is True

        window._on_status_ready(repo_id, status)
        assert row.is_busy is False
        assert row.check_button.icon().isNull() is True
        assert window._check_spinner.busy is False


def test_startup_checks_all_repos_with_fetch(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    first = tmp_path / "startup-a"
    second = tmp_path / "startup-b"
    first.mkdir()
    second.mkdir()
    with db_factory() as session:
        a = add_repository(session, first)
        b = add_repository(session, second)
        a_id, b_id = a.id, b.id
        session.commit()

    with patch.object(MainWindow, "_start_status_check") as start_check:
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    assert window._pending_checks == 2
    assert window._check_spinner.busy is True
    # Spinner must not lock width() from before show (often default 640).
    assert window.check_button.minimumWidth() == 0
    assert window.check_button.sizeHint().width() < 300
    assert {(call.args[0], call.kwargs.get("fetch")) for call in start_check.call_args_list} == {
        (a_id, True),
        (b_id, True),
    }


def test_local_poll_checks_without_fetch(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "poll-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    with patch.object(window, "_start_status_check") as start_check:
        window._poll_local_changes()

    start_check.assert_called_once_with(repo_id, repo_dir, fetch=False, silent=True)

    row = window._rows[repo_id]
    row.set_busy(True, action="pull")
    window._pending_checks = 1
    with patch.object(window, "_start_status_check") as start_check:
        window._poll_local_changes()
    start_check.assert_not_called()

    window._pending_checks = 0
    with patch.object(window, "_start_status_check") as start_check:
        window._poll_local_changes()
    start_check.assert_not_called()

    row.set_busy(False)
    status = RepoStatus(ahead=1, behind=0, changed=5, branch="main", upstream="origin/main")
    window._pending_checks = 1
    window._check_spinner.start(keep_text=True)
    window._on_status_ready(repo_id, status, silent=True)
    assert window._pending_checks == 1
    assert window._check_spinner.busy is True
    assert row.changes_button.text() == "5 changes"


def test_poll_on_window_activation(qtbot, db_factory: SessionFactory) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    event = QEvent(QEvent.Type.ActivationChange)
    with patch.object(window, "_poll_local_changes") as poll:
        with patch.object(window, "isActiveWindow", return_value=True):
            window.changeEvent(event)
        poll.assert_called_once()

        poll.reset_mock()
        with patch.object(window, "isActiveWindow", return_value=False):
            window.changeEvent(event)
        poll.assert_not_called()


def test_folder_button_opens_file_manager(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    repo_dir = tmp_path / "open-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)
    row = window._rows[repo_id]
    assert not row.folder_button.icon().isNull()

    with patch("mugitus.widgets.repo_row.QDesktopServices.openUrl") as open_url:
        qtbot.mouseClick(row.folder_button, Qt.MouseButton.LeftButton)

    open_url.assert_called_once()
    opened = open_url.call_args.args[0]
    assert Path(opened.toLocalFile()) == repo_dir


def test_terminal_button_opens_terminal(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    repo_dir = tmp_path / "terminal-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)
    row = window._rows[repo_id]
    assert not row.terminal_button.icon().isNull()

    with patch("mugitus.widgets.repo_row.open_terminal") as open_term:
        qtbot.mouseClick(row.terminal_button, Qt.MouseButton.LeftButton)

    open_term.assert_called_once_with(str(repo_dir))


def test_github_button_opens_browser(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "origin-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    window._on_status_ready(
        repo_id,
        RepoStatus(
            ahead=0,
            behind=0,
            changed=0,
            branch="main",
            upstream="origin/main",
            origin="git@github.com:acme/demo.git",
        ),
    )
    row = window._rows[repo_id]
    assert row.origin_url == "git@github.com:acme/demo.git"
    assert row.origin_host == "github"
    assert not row.github_button.isHidden()
    assert row.bitbucket_button.isHidden()
    assert row.web_button.isHidden()
    assert not row.github_button.icon().isNull()

    with patch("mugitus.widgets.repo_row.QDesktopServices.openUrl") as open_url:
        qtbot.mouseClick(row.github_button, Qt.MouseButton.LeftButton)

    open_url.assert_called_once()
    assert open_url.call_args.args[0].toString() == "https://github.com/acme/demo"


def test_bitbucket_button_opens_browser(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "bitbucket-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    window._on_status_ready(
        repo_id,
        RepoStatus(
            ahead=0,
            behind=0,
            changed=0,
            branch="main",
            upstream="origin/main",
            origin="git@bitbucket.org:acme/demo.git",
        ),
    )
    row = window._rows[repo_id]
    assert row.origin_host == "bitbucket"
    assert row.github_button.isHidden()
    assert not row.bitbucket_button.isHidden()
    assert not row.bitbucket_button.icon().isNull()

    with patch("mugitus.widgets.repo_row.QDesktopServices.openUrl") as open_url:
        qtbot.mouseClick(row.bitbucket_button, Qt.MouseButton.LeftButton)

    open_url.assert_called_once()
    assert open_url.call_args.args[0].toString() == "https://bitbucket.org/acme/demo"


def test_changes_click_shows_files(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    repo_dir = tmp_path / "dirty-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)
    window._on_status_ready(
        repo_id,
        RepoStatus(ahead=0, behind=0, changed=2, branch="main", upstream="origin/main"),
    )
    row = window._rows[repo_id]

    with (
        patch("mugitus.app.list_changed_files", return_value=["a.py", "b.py"]) as list_files,
        patch("mugitus.app.QDialog.exec", return_value=0) as dialog_exec,
    ):
        qtbot.mouseClick(row.changes_button, Qt.MouseButton.LeftButton)

    list_files.assert_called_once_with(repo_dir)
    dialog_exec.assert_called_once()


def test_open_changed_file_uses_desktop_services(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    repo_dir = tmp_path / "changed-file-repo"
    repo_dir.mkdir()
    target = repo_dir / "a.py"
    target.write_text("print('hi')\n", encoding="utf-8")

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    item = QListWidgetItem("a.py")
    with patch("mugitus.app.QDesktopServices.openUrl", return_value=True) as open_url:
        window._open_changed_file(repo_dir, item)

    open_url.assert_called_once()
    opened = open_url.call_args.args[0]
    assert Path(opened.toLocalFile()) == target.resolve()


def test_delete_changed_files_confirms_and_removes(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    repo_dir = tmp_path / "delete-repo"
    repo_dir.mkdir()
    first = repo_dir / "a.tmp"
    second = repo_dir / "b.tmp"
    first.write_text("1", encoding="utf-8")
    second.write_text("2", encoding="utf-8")

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    with patch(
        "mugitus.app.QMessageBox.question",
        return_value=QMessageBox.StandardButton.No,
    ):
        deleted, errors = window._delete_changed_files(window, repo_dir, ["a.tmp"])
    assert (deleted, errors) == (0, [])
    assert first.exists()

    with patch(
        "mugitus.app.QMessageBox.question",
        return_value=QMessageBox.StandardButton.Yes,
    ):
        deleted, errors = window._delete_changed_files(window, repo_dir, ["a.tmp", "b.tmp"])
    assert deleted == 2
    assert errors == []
    assert not first.exists()
    assert not second.exists()


def test_changes_hidden_when_clean(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "clean-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)
    row = window._rows[repo_id]

    assert row.changes_button.isHidden()
    with patch("mugitus.app.list_changed_files") as list_files:
        row.changes_button.click()
    list_files.assert_not_called()


def test_reorder_persists_and_reloads(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    first = tmp_path / "alpha"
    second = tmp_path / "beta"
    first.mkdir()
    second.mkdir()
    with db_factory() as session:
        a = add_repository(session, first)
        b = add_repository(session, second)
        a_id, b_id = a.id, b.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    assert window.list_container.ordered_ids() == [a_id, b_id]
    assert window.list_container._move_repo(a_id, 2) is True
    assert window.list_container.ordered_ids() == [b_id, a_id]
    window._on_order_changed(window.list_container.ordered_ids())

    with db_factory() as session:
        assert [repo.id for repo in list_repositories(session)] == [b_id, a_id]

    with patch.object(MainWindow, "_on_check_updates"):
        reloaded = MainWindow(session_factory=db_factory)
    qtbot.addWidget(reloaded)
    assert reloaded.list_container.ordered_ids() == [b_id, a_id]
    assert reloaded._rows[b_id].acceptDrops() is True
    assert reloaded._rows[b_id].drag_handle.toolTip() == "Drag to reorder"


def test_update_all_pulls_only_behind_repos(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    behind_dir = tmp_path / "behind-repo"
    clean_dir = tmp_path / "clean-repo"
    behind_dir.mkdir()
    clean_dir.mkdir()
    with db_factory() as session:
        behind = add_repository(session, behind_dir)
        clean = add_repository(session, clean_dir)
        behind_id, clean_id = behind.id, clean.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    window._on_status_ready(
        behind_id,
        RepoStatus(ahead=0, behind=2, changed=0, branch="main", upstream="origin/main"),
    )
    window._on_status_ready(
        clean_id,
        RepoStatus(ahead=1, behind=0, changed=0, branch="main", upstream="origin/main"),
    )
    assert window._rows[behind_id].behind_count == 2
    assert window._rows[clean_id].behind_count == 0
    assert window.update_all_button.isEnabled() is True

    with patch.object(window, "_start_action") as start_action:
        window._on_update_all()

    start_action.assert_called_once_with(behind_id, "pull")
    assert window._pending_updates == 1
    assert window._update_all_ids == {behind_id}
    assert window._update_all_total == 1
    assert window._update_all_up_to_date == 1
    assert window._update_all_spinner.busy is True
    assert window.update_all_button.isEnabled() is True
    assert window.check_button.isEnabled() is False

    window._on_update_all()
    assert window._pending_updates == 1

    window._on_action_finished(
        behind_id,
        GitResult(
            ok=True,
            message="Pulled",
            status=RepoStatus(ahead=0, behind=0, changed=0, branch="main", upstream="origin/main"),
        ),
    )

    assert window._pending_updates == 0
    assert window._update_all_succeeded == 1
    assert window._update_all_failed == 0
    assert window._update_all_spinner.busy is False
    assert window.update_all_button.isEnabled() is True
    assert window.check_button.isEnabled() is True
    assert window.statusBar().currentMessage() == (
        "Update finished: 1 updated, 1 already up to date"
    )


def test_update_all_nothing_to_update(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    repo_dir = tmp_path / "up-to-date-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    window._on_status_ready(
        repo_id,
        RepoStatus(ahead=0, behind=0, changed=0, branch="main", upstream="origin/main"),
    )

    with patch.object(window, "_start_action") as start_action:
        window._on_update_all()

    start_action.assert_not_called()
    assert window._pending_updates == 0
    assert window._update_all_spinner.busy is False
    assert window.update_all_button.isEnabled() is True
    assert window.statusBar().currentMessage() == "All repositories are up to date"


def test_update_all_counts_failures(qtbot, db_factory: SessionFactory, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    first_dir = tmp_path / "update-a"
    second_dir = tmp_path / "update-b"
    first_dir.mkdir()
    second_dir.mkdir()
    with db_factory() as session:
        first = add_repository(session, first_dir)
        second = add_repository(session, second_dir)
        first_id, second_id = first.id, second.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    for repo_id in (first_id, second_id):
        window._on_status_ready(
            repo_id,
            RepoStatus(ahead=0, behind=1, changed=0, branch="main", upstream="origin/main"),
        )

    with patch.object(window, "_start_action") as start_action:
        window._on_update_all()
    assert start_action.call_count == 2

    window._on_action_finished(
        first_id,
        GitResult(
            ok=True,
            message="Pulled",
            status=RepoStatus(ahead=0, behind=0, changed=0, branch="main", upstream="origin/main"),
        ),
    )
    assert window._pending_updates == 1
    assert window._update_all_spinner.busy is True

    window._on_action_finished(
        second_id,
        GitResult(ok=False, message="diverged"),
    )

    assert window._pending_updates == 0
    assert window._update_all_succeeded == 1
    assert window._update_all_failed == 1
    assert window._update_all_spinner.busy is False
    assert window.update_all_button.isEnabled() is True
    assert window._rows[second_id].status_label.text() == "diverged"
    assert window.statusBar().currentMessage() == "Update finished: 1 updated, 1 failed"


def test_update_all_waits_for_remote_check(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory, tmp_path: Path
) -> None:
    repo_dir = tmp_path / "waiting-repo"
    repo_dir.mkdir()
    with db_factory() as session:
        repo = add_repository(session, repo_dir)
        repo_id = repo.id
        session.commit()

    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    window._on_status_ready(
        repo_id,
        RepoStatus(ahead=0, behind=3, changed=0, branch="main", upstream="origin/main"),
    )
    window._pending_checks = 1

    with patch.object(window, "_start_action") as start_action:
        window._on_update_all()

    start_action.assert_not_called()
    assert window._pending_updates == 0
    assert window.statusBar().currentMessage() == "Wait for the remote check to finish"


def test_update_app_action_in_menu_bar_next_to_settings(qtbot, db_factory: SessionFactory) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    assert window.findChild(QPushButton, "updateAppButton") is None
    action = window.findChild(QAction, "updateAppAction")
    assert action is window.update_app_action
    assert action.text() == "Update App"
    assert action.isEnabled() is False

    menu_bar_texts = [menu_action.text() for menu_action in window.menuBar().actions()]
    assert menu_bar_texts.index("Update App") == menu_bar_texts.index("&Settings") + 1

    window._start_update_spinner()
    assert window._update_spinner_timer.isActive()
    assert not action.icon().isNull()

    window._on_update_check_finished(True, "9.9.9")
    assert not window._update_spinner_timer.isActive()
    assert action.icon().isNull()
    assert action.isEnabled() is True
    assert action.text() == "Update to 9.9.9"
    assert window.statusBar().currentMessage() == "Update available: 9.9.9"

    window._on_update_check_finished(False, "Already on latest version")
    assert action.isEnabled() is False
    assert action.text() == "Update App"


def test_on_update_app_starts_download_worker(qtbot, db_factory: SessionFactory) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)
    window._on_update_check_finished(True, "9.9.9")

    fake_pool = MagicMock()
    with (
        patch("mugitus.app.UpdateDownloadWorker") as worker_cls,
        patch.object(window, "_pool", fake_pool),
    ):
        window._on_update_app()

    worker_cls.assert_called_once_with(window._signals)
    fake_pool.start.assert_called_once_with(worker_cls.return_value)
    assert not window.update_app_action.isEnabled()
    assert not window.check_app_updates_action.isEnabled()
    assert window._update_spinner_timer.isActive()


def test_show_status_stays_single_line_and_clears(  # type: ignore[no-untyped-def]
    qtbot, db_factory: SessionFactory
) -> None:
    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)
    window.resize(900, 600)
    window.show()

    diffstat = "\n".join(f" lglz-front/src/file{i}.ts | {i} ++++" for i in range(200))
    window.show_status(f"Fast-forward\n{diffstat}", 50)

    assert "\n" not in window.status_label.text()
    assert "\n" not in window.statusBar().currentMessage()
    assert len(window.status_label.text()) <= 300
    assert window.status_label.height() < 40
    assert window.statusBar().height() < 60

    qtbot.wait(150)
    assert window.status_label.text() == ""
    assert window.statusBar().currentMessage() == ""
