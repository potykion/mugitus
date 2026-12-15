from __future__ import annotations

import uuid
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

from mugitus.app import MainWindow
from mugitus.db.session import SessionFactory
from mugitus.single_instance import APP_SERVER_NAME, SingleInstanceGuard


def _unique_name() -> str:
    return f"mugitus-test-{uuid.uuid4().hex}"


def _guard(server_name: str) -> SingleInstanceGuard:
    app = QApplication.instance()
    assert isinstance(app, QApplication)
    return SingleInstanceGuard(app, server_name)


def test_local_server_classes_come_from_qtnetwork() -> None:
    # Regression: importing these from PySide6.QtCore raises ImportError
    # and crashes the PyInstaller build at startup.
    assert QLocalServer.__module__ == "PySide6.QtNetwork"
    assert QLocalSocket.__module__ == "PySide6.QtNetwork"
    assert APP_SERVER_NAME


def test_first_instance_is_not_running_elsewhere(qtbot) -> None:  # type: ignore[no-untyped-def]
    first = _guard(_unique_name())
    try:
        assert first.is_running_elsewhere() is False
        assert first.listen(lambda: None) is True
    finally:
        first.close()


def test_second_instance_reports_running_and_activates_first(qtbot) -> None:  # type: ignore[no-untyped-def]
    name = _unique_name()
    first = _guard(name)
    second: SingleInstanceGuard | None = None
    activated: list[bool] = []
    try:
        assert first.is_running_elsewhere() is False
        assert first.listen(lambda: activated.append(True)) is True

        second = _guard(name)
        assert second.is_running_elsewhere() is True
        assert second.listen(lambda: None) is False

        qtbot.waitUntil(lambda: activated == [True], timeout=5000)
    finally:
        if second is not None:
            second.close()
        first.close()


def test_activation_before_listen_is_delivered_on_listen(qtbot) -> None:  # type: ignore[no-untyped-def]
    name = _unique_name()
    first = _guard(name)
    second: SingleInstanceGuard | None = None
    activated: list[bool] = []
    try:
        # Poke arrives before the owner registers its callback.
        second = _guard(name)
        assert second.is_running_elsewhere() is True

        assert first.listen(lambda: activated.append(True)) is True
        qtbot.waitUntil(lambda: len(activated) >= 1, timeout=5000)
    finally:
        if second is not None:
            second.close()
        first.close()


def test_new_instance_takes_over_after_first_close(qtbot) -> None:  # type: ignore[no-untyped-def]
    name = _unique_name()
    first = _guard(name)
    assert first.is_running_elsewhere() is False
    first.close()

    third = _guard(name)
    try:
        assert third.is_running_elsewhere() is False
        assert third.listen(lambda: None) is True
    finally:
        third.close()


def test_raise_window_restores_minimized(qtbot, db_factory: SessionFactory) -> None:  # type: ignore[no-untyped-def]
    with patch.object(MainWindow, "_on_check_updates"):
        window = MainWindow(session_factory=db_factory)
    qtbot.addWidget(window)

    with (
        patch.object(window, "windowState", return_value=Qt.WindowState.WindowMinimized),
        patch.object(window, "setWindowState") as set_state,
        patch.object(window, "showNormal") as show_normal,
        patch.object(window, "show") as show,
        patch.object(window, "raise_") as raise_,
        patch.object(window, "activateWindow") as activate,
    ):
        window.raise_window()

    set_state.assert_called_once_with(Qt.WindowState(0))
    show_normal.assert_called_once()
    show.assert_called_once()
    raise_.assert_called_once()
    activate.assert_called_once()
