from __future__ import annotations

import shutil
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from mugitus import autostart
from mugitus.app import MainWindow


def test_launch_command_frozen(tmp_path: Path) -> None:
    installed = tmp_path / "mugitus.exe"
    with (
        patch.object(autostart, "is_frozen", return_value=True),
        patch.object(autostart, "installed_exe_path", return_value=installed),
    ):
        assert autostart.launch_command() == f'"{installed.resolve()}"'


def test_launch_command_dev() -> None:
    exe = str(Path(sys.executable).resolve())
    with patch.object(autostart, "is_frozen", return_value=False):
        assert autostart.launch_command() == f'"{exe}" -m mugitus'


def test_ensure_installed_exe_copies(tmp_path: Path) -> None:
    src = tmp_path / "download" / "mugitus (1).exe"
    src.parent.mkdir()
    src.write_bytes(b"exe-bytes")
    dest = tmp_path / "appdata" / "mugitus.exe"

    with (
        patch.object(autostart, "is_frozen", return_value=True),
        patch.object(sys, "executable", str(src)),
        patch.object(autostart, "installed_exe_path", return_value=dest),
    ):
        assert autostart.ensure_installed_exe() == dest

    assert dest.read_bytes() == b"exe-bytes"


def test_ensure_installed_exe_skips_when_running_from_dest(tmp_path: Path) -> None:
    dest = tmp_path / "mugitus.exe"
    dest.write_bytes(b"same")
    with (
        patch.object(autostart, "is_frozen", return_value=True),
        patch.object(sys, "executable", str(dest)),
        patch.object(autostart, "installed_exe_path", return_value=dest),
        patch.object(shutil, "copy2") as copy2,
    ):
        assert autostart.ensure_installed_exe() == dest
        copy2.assert_not_called()


def test_is_enabled_missing_value() -> None:
    with (
        patch.object(sys, "platform", "win32"),
        patch.object(autostart, "_read_run_value", return_value=None),
    ):
        assert autostart.is_enabled() is False


def test_set_enabled_writes_installed_command(tmp_path: Path) -> None:
    installed = tmp_path / "mugitus.exe"
    with (
        patch.object(sys, "platform", "win32"),
        patch.object(autostart, "is_frozen", return_value=True),
        patch.object(autostart, "ensure_installed_exe", return_value=installed),
        patch.object(autostart, "installed_exe_path", return_value=installed),
        patch.object(autostart, "_write_run_value") as write_run,
    ):
        autostart.set_enabled(True)
        write_run.assert_called_once_with(f'"{installed.resolve()}"')


def test_set_enabled_deletes() -> None:
    with (
        patch.object(sys, "platform", "win32"),
        patch.object(autostart, "_delete_run_value") as delete_run,
    ):
        autostart.set_enabled(False)
        delete_run.assert_called_once()


def test_set_enabled_rejects_non_windows() -> None:
    with (
        patch.object(sys, "platform", "linux"),
        pytest.raises(RuntimeError, match="Windows"),
    ):
        autostart.set_enabled(True)


def test_sync_if_enabled_rewrites_stale_path(tmp_path: Path) -> None:
    installed = tmp_path / "mugitus.exe"
    with (
        patch.object(sys, "platform", "win32"),
        patch.object(autostart, "is_enabled", return_value=True),
        patch.object(autostart, "is_frozen", return_value=True),
        patch.object(autostart, "ensure_installed_exe", return_value=installed) as ensure,
        patch.object(autostart, "installed_exe_path", return_value=installed),
        patch.object(autostart, "_write_run_value") as write_run,
    ):
        autostart.sync_if_enabled()
        ensure.assert_called_once()
        write_run.assert_called_once_with(f'"{installed.resolve()}"')


def test_sync_if_enabled_noop_when_disabled() -> None:
    with (
        patch.object(sys, "platform", "win32"),
        patch.object(autostart, "is_frozen", return_value=True),
        patch.object(autostart, "is_enabled", return_value=False),
        patch.object(autostart, "ensure_installed_exe") as ensure,
        patch.object(autostart, "_write_run_value") as write_run,
    ):
        autostart.sync_if_enabled()
        ensure.assert_not_called()
        write_run.assert_not_called()


def test_sync_if_enabled_noop_when_not_frozen() -> None:
    with (
        patch.object(sys, "platform", "win32"),
        patch.object(autostart, "is_frozen", return_value=False),
        patch.object(autostart, "is_enabled", return_value=True),
        patch.object(autostart, "ensure_installed_exe") as ensure,
        patch.object(autostart, "_write_run_value") as write_run,
    ):
        autostart.sync_if_enabled()
        ensure.assert_not_called()
        write_run.assert_not_called()


def test_menu_action_toggles_autostart(qtbot, db_factory) -> None:  # type: ignore[no-untyped-def]
    with (
        patch.object(MainWindow, "_poll_local_changes"),
        patch("mugitus.app.autostart.is_supported", return_value=True),
        patch("mugitus.app.autostart.is_enabled", return_value=False),
        patch("mugitus.app.autostart.sync_if_enabled"),
    ):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    action = window.launch_at_startup_action
    assert action.isEnabled()
    assert not action.isChecked()

    with patch("mugitus.app.autostart.set_enabled") as set_enabled:
        action.trigger()
        set_enabled.assert_called_once_with(True)
        assert action.isChecked()


def test_menu_action_disabled_off_windows(qtbot, db_factory) -> None:  # type: ignore[no-untyped-def]
    with (
        patch.object(MainWindow, "_poll_local_changes"),
        patch("mugitus.app.autostart.is_supported", return_value=False),
        patch("mugitus.app.autostart.sync_if_enabled"),
    ):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    action = window.launch_at_startup_action
    assert not action.isEnabled()
    assert action.objectName() == "launchAtStartupAction"
