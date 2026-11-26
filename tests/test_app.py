from __future__ import annotations

from PySide6.QtWidgets import QLabel

from mugitus import __version__
from mugitus.app import MainWindow, create_app


def test_version() -> None:
    assert __version__ == "0.1.0"


def test_main_window_shows_hello_world(qtbot) -> None:  # type: ignore[no-untyped-def]
    _app, window = create_app([])
    qtbot.addWidget(window)

    label = window.findChild(QLabel, "helloLabel")
    assert isinstance(label, QLabel)
    assert label.text() == "Hello World"
    assert window.windowTitle() == "Mugitus"


def test_main_window_constructs() -> None:
    window = MainWindow()
    assert window.hello_label.text() == "Hello World"
