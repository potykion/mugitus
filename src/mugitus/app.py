"""PySide6 application entry and main window."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Mugitus")
        self.setMinimumSize(420, 240)

        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.hello_label = QLabel("Hello World")
        self.hello_label.setObjectName("helloLabel")
        self.hello_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.hello_label)

        self.setCentralWidget(central)


def create_app(argv: list[str] | None = None) -> tuple[QApplication, MainWindow]:
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(argv or sys.argv)
    window = MainWindow()
    return app, window


def run(argv: list[str] | None = None) -> int:
    app, window = create_app(argv)
    window.show()
    return app.exec()
