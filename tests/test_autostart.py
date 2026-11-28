from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from mugitus import autostart
from mugitus.app import MainWindow


def test_launch_command_frozen() -> None:
    exe = str(Path(sys.executable).resolve())
    with patch.object(sys, "frozen", True, create=True):
        assert autostart.launch_command() == f'"{exe}"'


def test_launch_command_dev() -> None:
    exe = str(Path(sys.executable).resolve())
    with patch.object(sys, "frozen", False, create=True):
        assert autostart.launch_command() == f'"{exe}" -m mugitus'


def test_is_enabled_missing_value() -> None:
    mock_winreg = MagicMock()
    mock_winreg.OpenKey.side_effect = OSError("missing")
    with (
        patch.object(autostart, "is_supported", return_value=True),
        patch.dict("sys.modules", {"winreg": mock_winreg}),
    ):
        assert autostart.is_enabled() is False


def test_set_enabled_writes_and_deletes() -> None:
    mock_key = MagicMock()
    mock_winreg = MagicMock()
    mock_winreg.HKEY_CURRENT_USER = object()
    mock_winreg.KEY_SET_VALUE = 2
    mock_winreg.REG_SZ = 1
    mock_winreg.OpenKey.return_value.__enter__.return_value = mock_key

    with (
        patch.object(autostart, "is_supported", return_value=True),
        patch.object(autostart, "launch_command", return_value='"C:\\mugitus.exe"'),
        patch.dict("sys.modules", {"winreg": mock_winreg}),
    ):
        autostart.set_enabled(True)
        mock_winreg.SetValueEx.assert_called_once_with(
            mock_key,
            autostart.VALUE_NAME,
            0,
            mock_winreg.REG_SZ,
            '"C:\\mugitus.exe"',
        )

        autostart.set_enabled(False)
        mock_winreg.DeleteValue.assert_called_once_with(mock_key, autostart.VALUE_NAME)


def test_set_enabled_rejects_non_windows() -> None:
    with (
        patch.object(autostart, "is_supported", return_value=False),
        pytest.raises(RuntimeError, match="Windows"),
    ):
        autostart.set_enabled(True)


def test_menu_action_toggles_autostart(qtbot, db_factory) -> None:  # type: ignore[no-untyped-def]
    with (
        patch.object(MainWindow, "_poll_local_changes"),
        patch("mugitus.app.autostart.is_supported", return_value=True),
        patch("mugitus.app.autostart.is_enabled", return_value=False),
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
    ):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    action = window.launch_at_startup_action
    assert not action.isEnabled()
    assert action.objectName() == "launchAtStartupAction"
