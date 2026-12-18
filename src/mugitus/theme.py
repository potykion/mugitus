"""Application visual theme (Qt Style Sheets)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QWidget

APP_STYLESHEET = """
QWidget {
    font-family: "Segoe UI", "Inter", "Helvetica Neue", sans-serif;
    font-size: 13px;
    color: #1e293b;
}

QMainWindow,
QDialog {
    background: #eef2f6;
}

QListWidget {
    background: #ffffff;
    color: #1e293b;
    border: 1px solid #dbe3ee;
    border-radius: 10px;
    padding: 4px;
    outline: none;
}

QListWidget::item {
    color: #1e293b;
    padding: 6px 8px;
    border-radius: 6px;
}

QListWidget::item:selected {
    background: #e0f2fe;
    color: #0f172a;
}

QListWidget::item:hover:!selected {
    background: #f1f5f9;
}

QMessageBox {
    background: #eef2f6;
}

QMessageBox QLabel {
    color: #1e293b;
}

QStatusBar {
    background: #e8eef4;
    color: #64748b;
    border-top: 1px solid #d7dee8;
    padding: 4px 10px;
    font-size: 12px;
}

QMenuBar {
    background: #eef2f6;
    color: #334155;
    border-bottom: 1px solid #d7dee8;
    padding: 2px 6px;
}

QMenuBar::item {
    background: transparent;
    padding: 4px 10px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background: #e2e8f0;
    color: #0f172a;
}

QMenu {
    background: #ffffff;
    color: #1e293b;
    border: 1px solid #dbe3ee;
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}

QMenu::item:selected {
    background: #e0f2fe;
    color: #0f172a;
}

QMenu::indicator {
    width: 14px;
    height: 14px;
    margin-left: 6px;
}

QScrollArea#repoScroll {
    background: transparent;
    border: none;
}

QWidget#centralRoot,
QWidget#listContainer {
    background: transparent;
}

QLabel#brandTitle {
    font-size: 22px;
    font-weight: 700;
    color: #0f172a;
    letter-spacing: -0.3px;
}

QLabel#brandSubtitle {
    font-size: 12px;
    color: #64748b;
    padding-bottom: 2px;
}

QLabel#versionLabel {
    font-size: 12px;
    color: #94a3b8;
    padding-left: 10px;
}

QLabel#emptyLabel {
    font-size: 14px;
    color: #64748b;
    padding: 48px 24px;
    background: #ffffff;
    border: 1px dashed #cbd5e1;
    border-radius: 14px;
}

QFrame[role="repoCard"] {
    background: #ffffff;
    border: 1px solid #dbe3ee;
    border-radius: 14px;
}

QLabel[role="dragHandle"] {
    color: #94a3b8;
    font-size: 14px;
    font-weight: 700;
    padding: 0 2px;
}

QLabel[role="dragHandle"]:hover {
    color: #64748b;
}

QLabel[role="repoName"] {
    font-size: 15px;
    font-weight: 700;
    color: #0f172a;
}

QLabel[role="repoStatus"] {
    font-size: 12px;
    color: #b45309;
    background: #fff7ed;
    border: 1px solid #fed7aa;
    border-radius: 8px;
    padding: 6px 8px;
}

QPushButton {
    border-radius: 6px;
    padding: 4px 10px;
    font-weight: 600;
    border: 1px solid transparent;
}

QPushButton:disabled {
    color: #94a3b8;
    background: #e2e8f0;
    border-color: #e2e8f0;
}

QPushButton#addRepoButton {
    background: #0f766e;
    color: #ffffff;
    border-color: #0f766e;
    padding: 6px 12px;
}

QPushButton#addRepoButton:hover {
    background: #0d9488;
    border-color: #0d9488;
}

QPushButton#addRepoButton:pressed {
    background: #115e59;
}

QPushButton#checkUpdatesButton {
    background: #ffffff;
    color: #334155;
    border: 1px solid #cbd5e1;
    padding: 6px 12px;
}

QPushButton#checkUpdatesButton:hover {
    background: #f8fafc;
    border-color: #94a3b8;
}

QPushButton#checkUpdatesButton:pressed {
    background: #e2e8f0;
}

QPushButton#updateAllButton {
    background: #2563eb;
    color: #ffffff;
    border: 1px solid #2563eb;
    padding: 6px 12px;
}

QPushButton#updateAllButton:hover {
    background: #1d4ed8;
    border-color: #1d4ed8;
}

QPushButton#updateAllButton:pressed {
    background: #1e40af;
    border-color: #1e40af;
}

QPushButton#updateAllButton:disabled {
    background: #e2e8f0;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QPushButton[role="changesAction"] {
    background: #fff7ed;
    color: #b45309;
    border: 1px solid #fed7aa;
    padding: 2px 8px;
    font-size: 12px;
    min-width: 68px;
}

QPushButton[role="changesAction"]:hover {
    background: #ffedd5;
    border-color: #fdba74;
}

QPushButton[role="changesAction"]:pressed {
    background: #fed7aa;
}

QPushButton[role="pullAction"] {
    background: #eff6ff;
    color: #1d4ed8;
    border: 1px solid #bfdbfe;
    padding: 2px 8px;
    font-size: 12px;
    min-width: 68px;
}

QPushButton[role="pullAction"]:hover {
    background: #dbeafe;
    border-color: #93c5fd;
}

QPushButton[role="pullAction"][hasCommits="true"] {
    background: #2563eb;
    color: #ffffff;
    border-color: #2563eb;
}

QPushButton[role="pullAction"][hasCommits="true"]:hover {
    background: #1d4ed8;
}

QPushButton[role="pushAction"] {
    background: #f0fdfa;
    color: #0f766e;
    border: 1px solid #99f6e4;
    padding: 2px 8px;
    font-size: 12px;
    min-width: 68px;
}

QPushButton[role="pushAction"]:hover {
    background: #ccfbf1;
    border-color: #5eead4;
}

QPushButton[role="pushAction"][hasCommits="true"] {
    background: #0f766e;
    color: #ffffff;
    border-color: #0f766e;
}

QPushButton[role="pushAction"][hasCommits="true"]:hover {
    background: #0d9488;
}

QPushButton[role="linkAction"] {
    background: transparent;
    border: 1px solid #e2e8f0;
    padding: 0;
}

QPushButton[role="linkAction"]:hover {
    background: #f1f5f9;
    border-color: #cbd5e1;
}

QPushButton[role="linkAction"]:pressed {
    background: #e2e8f0;
    border-color: #94a3b8;
}

QPushButton[role="secondaryAction"] {
    background: #ffffff;
    color: #334155;
    border: 1px solid #cbd5e1;
    padding: 2px 8px;
    font-size: 12px;
    min-width: 44px;
}

QPushButton[role="secondaryAction"]:hover {
    background: #f8fafc;
    border-color: #94a3b8;
}

QPushButton[role="secondaryAction"]:pressed {
    background: #e2e8f0;
}

QPushButton[role="menuAction"] {
    background: transparent;
    color: #94a3b8;
    border: 1px solid transparent;
    padding: 0;
    font-size: 12px;
    min-width: 22px;
    max-width: 22px;
}

QPushButton[role="menuAction"]:hover {
    background: #f1f5f9;
    color: #475569;
    border-color: #e2e8f0;
}

QPushButton[role="menuAction"]:pressed {
    background: #e2e8f0;
    color: #334155;
}

QPushButton[role="deleteAction"] {
    background: #fef2f2;
    color: #b91c1c;
    border: 1px solid #fecaca;
    padding: 4px 10px;
}

QPushButton[role="deleteAction"]:hover {
    background: #fee2e2;
    border-color: #fca5a5;
}

QPushButton[role="deleteAction"]:pressed {
    background: #fecaca;
}

QPushButton[role="deleteAction"]:disabled {
    background: #f8fafc;
    color: #94a3b8;
    border-color: #e2e8f0;
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 4px 2px;
}

QScrollBar::handle:vertical {
    background: #c5d0de;
    border-radius: 5px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    height: 0;
    background: none;
}
"""


def apply_theme(app: QApplication) -> None:
    """Force the light Fusion look even when the OS is in dark mode."""
    app.setStyle("Fusion")
    # Qt 6.8+: override system appearance so palettes stay light.
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
    app.setStyleSheet(APP_STYLESHEET)


def set_widget_role(widget: QWidget, role: str) -> None:
    widget.setProperty("role", role)
    refresh_style(widget)


def set_has_commits(widget: QWidget, has_commits: bool) -> None:
    widget.setProperty("hasCommits", "true" if has_commits else "false")
    refresh_style(widget)


def refresh_style(widget: QWidget) -> None:
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()
