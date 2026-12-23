"""Application visual themes (Qt Style Sheets, palettes, persistence)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from string import Template
from typing import Literal

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget

from mugitus.dwm import apply_caption_colors

ThemeMode = Literal["light", "dark", "system"]
ResolvedTheme = Literal["light", "dark"]

THEME_SETTING_KEY = "ui/theme"
DEFAULT_THEME_MODE: ThemeMode = "dark"


@dataclass(frozen=True)
class ThemePalette:
    """All colors needed by the stylesheet and runtime-painted widgets."""

    mode: ResolvedTheme
    is_dark: bool

    window_bg: str
    status_bg: str
    surface: str
    surface_alt: str
    hover_bg: str
    pressed_bg: str
    border: str
    border_strong: str
    border_hover: str
    text: str
    text_strong: str
    text_soft: str
    text_muted: str
    text_subtle: str
    selection_bg: str
    selection_text: str

    accent: str
    accent_hover: str
    accent_pressed: str
    on_accent: str
    primary: str
    primary_hover: str
    primary_pressed: str
    on_primary: str

    info_bg: str
    info_bg_hover: str
    info_border: str
    info_border_hover: str
    info_text: str
    success_bg: str
    success_bg_hover: str
    success_border: str
    success_border_hover: str
    success_text: str
    warning_bg: str
    warning_bg_hover: str
    warning_bg_pressed: str
    warning_border: str
    warning_border_hover: str
    warning_text: str
    danger_bg: str
    danger_bg_hover: str
    danger_bg_pressed: str
    danger_border: str
    danger_border_hover: str
    danger_text: str

    disabled_bg: str
    disabled_text: str
    scrollbar: str
    scrollbar_hover: str

    link_icon: str
    spinner_check: str
    spinner_pull: str
    spinner_push: str


LIGHT_PALETTE = ThemePalette(
    mode="light",
    is_dark=False,
    window_bg="#eef2f6",
    status_bg="#e8eef4",
    surface="#ffffff",
    surface_alt="#f8fafc",
    hover_bg="#f1f5f9",
    pressed_bg="#e2e8f0",
    border="#dbe3ee",
    border_strong="#cbd5e1",
    border_hover="#94a3b8",
    text="#1e293b",
    text_strong="#0f172a",
    text_soft="#334155",
    text_muted="#64748b",
    text_subtle="#94a3b8",
    selection_bg="#e0f2fe",
    selection_text="#0f172a",
    accent="#0f766e",
    accent_hover="#0d9488",
    accent_pressed="#115e59",
    on_accent="#ffffff",
    primary="#2563eb",
    primary_hover="#1d4ed8",
    primary_pressed="#1e40af",
    on_primary="#ffffff",
    info_bg="#eff6ff",
    info_bg_hover="#dbeafe",
    info_border="#bfdbfe",
    info_border_hover="#93c5fd",
    info_text="#1d4ed8",
    success_bg="#f0fdfa",
    success_bg_hover="#ccfbf1",
    success_border="#99f6e4",
    success_border_hover="#5eead4",
    success_text="#0f766e",
    warning_bg="#fff7ed",
    warning_bg_hover="#ffedd5",
    warning_bg_pressed="#fed7aa",
    warning_border="#fed7aa",
    warning_border_hover="#fdba74",
    warning_text="#b45309",
    danger_bg="#fef2f2",
    danger_bg_hover="#fee2e2",
    danger_bg_pressed="#fecaca",
    danger_border="#fecaca",
    danger_border_hover="#fca5a5",
    danger_text="#b91c1c",
    disabled_bg="#e2e8f0",
    disabled_text="#94a3b8",
    scrollbar="#c5d0de",
    scrollbar_hover="#94a3b8",
    link_icon="#475569",
    spinner_check="#334155",
    spinner_pull="#1d4ed8",
    spinner_push="#0f766e",
)

DARK_PALETTE = ThemePalette(
    mode="dark",
    is_dark=True,
    window_bg="#0f172a",
    status_bg="#0b1220",
    surface="#1e293b",
    surface_alt="#172033",
    hover_bg="#273449",
    pressed_bg="#334155",
    border="#334155",
    border_strong="#475569",
    border_hover="#64748b",
    text="#e2e8f0",
    text_strong="#f8fafc",
    text_soft="#cbd5e1",
    text_muted="#94a3b8",
    text_subtle="#64748b",
    selection_bg="#1e3a5f",
    selection_text="#f8fafc",
    accent="#0f766e",
    accent_hover="#0d9488",
    accent_pressed="#115e59",
    on_accent="#ffffff",
    primary="#2563eb",
    primary_hover="#1d4ed8",
    primary_pressed="#1e40af",
    on_primary="#ffffff",
    info_bg="#172554",
    info_bg_hover="#1e3a8a",
    info_border="#1e40af",
    info_border_hover="#2563eb",
    info_text="#93c5fd",
    success_bg="#042f2e",
    success_bg_hover="#134e4a",
    success_border="#115e59",
    success_border_hover="#0d9488",
    success_text="#5eead4",
    warning_bg="#3b1f0e",
    warning_bg_hover="#7c2d12",
    warning_bg_pressed="#9a3412",
    warning_border="#9a3412",
    warning_border_hover="#ea580c",
    warning_text="#fdba74",
    danger_bg="#450a0a",
    danger_bg_hover="#7f1d1d",
    danger_bg_pressed="#991b1b",
    danger_border="#991b1b",
    danger_border_hover="#dc2626",
    danger_text="#fca5a5",
    disabled_bg="#1e293b",
    disabled_text="#64748b",
    scrollbar="#475569",
    scrollbar_hover="#64748b",
    link_icon="#cbd5e1",
    spinner_check="#cbd5e1",
    spinner_pull="#93c5fd",
    spinner_push="#5eead4",
)

_STYLESHEET_TEMPLATE = Template(
    """
QWidget {
    font-family: "Segoe UI", "Inter", "Helvetica Neue", sans-serif;
    font-size: 13px;
    color: ${text};
}

QMainWindow,
QDialog {
    background: ${window_bg};
}

QToolTip {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 6px;
    padding: 4px 6px;
}

QListWidget {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 10px;
    padding: 4px;
    outline: none;
}

QListWidget::item {
    color: ${text};
    padding: 6px 8px;
    border-radius: 6px;
}

QListWidget::item:selected {
    background: ${selection_bg};
    color: ${selection_text};
}

QListWidget::item:hover:!selected {
    background: ${hover_bg};
}

QMessageBox {
    background: ${window_bg};
}

QMessageBox QLabel {
    color: ${text};
}

QStatusBar {
    background: ${status_bg};
    color: ${text_muted};
    border-top: 1px solid ${border};
    padding: 4px 10px;
    font-size: 12px;
}

QMenuBar {
    background: ${window_bg};
    color: ${text_soft};
    border-bottom: 1px solid ${border};
    padding: 2px 6px;
}

QMenuBar::item {
    background: transparent;
    padding: 4px 10px;
    border-radius: 4px;
}

QMenuBar::item:selected {
    background: ${pressed_bg};
    color: ${text_strong};
}

QMenu {
    background: ${surface};
    color: ${text};
    border: 1px solid ${border};
    border-radius: 8px;
    padding: 4px;
}

QMenu::item {
    padding: 6px 24px 6px 12px;
    border-radius: 4px;
}

QMenu::item:selected {
    background: ${selection_bg};
    color: ${selection_text};
}

QMenu::item:disabled {
    color: ${disabled_text};
}

QMenu::separator {
    height: 1px;
    background: ${border};
    margin: 4px 6px;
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
    color: ${text_strong};
    letter-spacing: -0.3px;
}

QLabel#brandSubtitle {
    font-size: 12px;
    color: ${text_muted};
    padding-bottom: 2px;
}

QLabel#versionLabel {
    font-size: 12px;
    color: ${text_subtle};
    padding-left: 10px;
}

QLabel#emptyLabel {
    font-size: 14px;
    color: ${text_muted};
    padding: 48px 24px;
    background: ${surface};
    border: 1px dashed ${border_strong};
    border-radius: 14px;
}

QFrame[role="repoCard"] {
    background: ${surface};
    border: 1px solid ${border};
    border-radius: 14px;
}

QLabel[role="dragHandle"] {
    color: ${text_subtle};
    font-size: 14px;
    font-weight: 700;
    padding: 0 2px;
}

QLabel[role="dragHandle"]:hover {
    color: ${text_muted};
}

QLabel[role="repoName"] {
    font-size: 15px;
    font-weight: 700;
    color: ${text_strong};
}

QLabel[role="repoStatus"] {
    font-size: 12px;
    color: ${warning_text};
    background: ${warning_bg};
    border: 1px solid ${warning_border};
    border-radius: 8px;
    padding: 6px 8px;
}

QPushButton {
    border-radius: 6px;
    padding: 4px 10px;
    font-weight: 600;
    background: ${surface_alt};
    color: ${text_soft};
    border: 1px solid ${border};
}

QPushButton:hover {
    background: ${hover_bg};
    border-color: ${border_strong};
}

QPushButton:pressed {
    background: ${pressed_bg};
}

QPushButton:disabled {
    color: ${disabled_text};
    background: ${disabled_bg};
    border-color: ${disabled_bg};
}

QPushButton#addRepoButton {
    background: ${accent};
    color: ${on_accent};
    border-color: ${accent};
    padding: 6px 12px;
}

QPushButton#addRepoButton:hover {
    background: ${accent_hover};
    border-color: ${accent_hover};
}

QPushButton#addRepoButton:pressed {
    background: ${accent_pressed};
}

QPushButton#checkUpdatesButton {
    background: ${surface};
    color: ${text_soft};
    border: 1px solid ${border_strong};
    padding: 6px 12px;
}

QPushButton#checkUpdatesButton:hover {
    background: ${surface_alt};
    border-color: ${border_hover};
}

QPushButton#checkUpdatesButton:pressed {
    background: ${pressed_bg};
}

QPushButton#updateAllButton {
    background: ${primary};
    color: ${on_primary};
    border: 1px solid ${primary};
    padding: 6px 12px;
}

QPushButton#updateAllButton:hover {
    background: ${primary_hover};
    border-color: ${primary_hover};
}

QPushButton#updateAllButton:pressed {
    background: ${primary_pressed};
    border-color: ${primary_pressed};
}

QPushButton#updateAllButton:disabled {
    background: ${disabled_bg};
    color: ${disabled_text};
    border-color: ${disabled_bg};
}

QPushButton[role="changesAction"] {
    background: ${warning_bg};
    color: ${warning_text};
    border: 1px solid ${warning_border};
    padding: 2px 8px;
    font-size: 12px;
    min-width: 68px;
}

QPushButton[role="changesAction"]:hover {
    background: ${warning_bg_hover};
    border-color: ${warning_border_hover};
}

QPushButton[role="changesAction"]:pressed {
    background: ${warning_bg_pressed};
}

QPushButton[role="pullAction"] {
    background: ${info_bg};
    color: ${info_text};
    border: 1px solid ${info_border};
    padding: 2px 8px;
    font-size: 12px;
    min-width: 68px;
}

QPushButton[role="pullAction"]:hover {
    background: ${info_bg_hover};
    border-color: ${info_border_hover};
}

QPushButton[role="pullAction"][hasCommits="true"] {
    background: ${primary};
    color: ${on_primary};
    border-color: ${primary};
}

QPushButton[role="pullAction"][hasCommits="true"]:hover {
    background: ${primary_hover};
}

QPushButton[role="pushAction"] {
    background: ${success_bg};
    color: ${success_text};
    border: 1px solid ${success_border};
    padding: 2px 8px;
    font-size: 12px;
    min-width: 68px;
}

QPushButton[role="pushAction"]:hover {
    background: ${success_bg_hover};
    border-color: ${success_border_hover};
}

QPushButton[role="pushAction"][hasCommits="true"] {
    background: ${accent};
    color: ${on_accent};
    border-color: ${accent};
}

QPushButton[role="pushAction"][hasCommits="true"]:hover {
    background: ${accent_hover};
}

QPushButton[role="linkAction"] {
    background: transparent;
    border: 1px solid ${border};
    padding: 0;
}

QPushButton[role="linkAction"]:hover {
    background: ${hover_bg};
    border-color: ${border_strong};
}

QPushButton[role="linkAction"]:pressed {
    background: ${pressed_bg};
    border-color: ${border_hover};
}

QPushButton[role="secondaryAction"] {
    background: ${surface};
    color: ${text_soft};
    border: 1px solid ${border_strong};
    padding: 2px 8px;
    font-size: 12px;
    min-width: 44px;
}

QPushButton[role="secondaryAction"]:hover {
    background: ${surface_alt};
    border-color: ${border_hover};
}

QPushButton[role="secondaryAction"]:pressed {
    background: ${pressed_bg};
}

QPushButton[role="menuAction"] {
    background: transparent;
    color: ${text_subtle};
    border: 1px solid transparent;
    padding: 0;
    font-size: 12px;
    min-width: 22px;
    max-width: 22px;
}

QPushButton[role="menuAction"]:hover {
    background: ${hover_bg};
    color: ${text_soft};
    border-color: ${border};
}

QPushButton[role="menuAction"]:pressed {
    background: ${pressed_bg};
    color: ${text};
}

QPushButton[role="deleteAction"] {
    background: ${danger_bg};
    color: ${danger_text};
    border: 1px solid ${danger_border};
    padding: 4px 10px;
}

QPushButton[role="deleteAction"]:hover {
    background: ${danger_bg_hover};
    border-color: ${danger_border_hover};
}

QPushButton[role="deleteAction"]:pressed {
    background: ${danger_bg_pressed};
}

QPushButton[role="deleteAction"]:disabled {
    background: ${surface_alt};
    color: ${disabled_text};
    border-color: ${disabled_bg};
}

QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 4px 2px;
}

QScrollBar::handle:vertical {
    background: ${scrollbar};
    border-radius: 5px;
    min-height: 28px;
}

QScrollBar::handle:vertical:hover {
    background: ${scrollbar_hover};
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {
    height: 0;
    background: none;
}

QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px 4px;
}

QScrollBar::handle:horizontal {
    background: ${scrollbar};
    border-radius: 5px;
    min-width: 28px;
}

QScrollBar::handle:horizontal:hover {
    background: ${scrollbar_hover};
}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal,
QScrollBar::sub-page:horizontal {
    width: 0;
    background: none;
}
"""
)


def build_stylesheet(palette: ThemePalette) -> str:
    """Render the QSS for `palette`."""
    return _STYLESHEET_TEMPLATE.substitute(asdict(palette))


def _build_qpalette(palette: ThemePalette) -> QPalette:
    """Build a matching QPalette so native/widget chrome follows the theme."""
    qpalette = QPalette()
    roles = {
        QPalette.ColorRole.Window: palette.window_bg,
        QPalette.ColorRole.WindowText: palette.text,
        QPalette.ColorRole.Base: palette.surface,
        QPalette.ColorRole.AlternateBase: palette.surface_alt,
        QPalette.ColorRole.ToolTipBase: palette.surface,
        QPalette.ColorRole.ToolTipText: palette.text,
        QPalette.ColorRole.Text: palette.text,
        QPalette.ColorRole.Button: palette.surface_alt,
        QPalette.ColorRole.ButtonText: palette.text,
        QPalette.ColorRole.BrightText: "#ffffff",
        QPalette.ColorRole.Highlight: palette.selection_bg,
        QPalette.ColorRole.HighlightedText: palette.selection_text,
        QPalette.ColorRole.PlaceholderText: palette.text_subtle,
        QPalette.ColorRole.Link: palette.info_text,
        QPalette.ColorRole.LinkVisited: palette.info_text,
        QPalette.ColorRole.Mid: palette.border,
        QPalette.ColorRole.Midlight: palette.border,
        QPalette.ColorRole.Dark: palette.border_strong,
        QPalette.ColorRole.Light: palette.surface_alt,
        QPalette.ColorRole.Shadow: "#000000",
    }
    for role, color in roles.items():
        qpalette.setColor(role, QColor(color))

    disabled = QPalette.ColorGroup.Disabled
    qpalette.setColor(disabled, QPalette.ColorRole.WindowText, QColor(palette.disabled_text))
    qpalette.setColor(disabled, QPalette.ColorRole.Text, QColor(palette.disabled_text))
    qpalette.setColor(disabled, QPalette.ColorRole.ButtonText, QColor(palette.disabled_text))
    qpalette.setColor(disabled, QPalette.ColorRole.Button, QColor(palette.disabled_bg))
    qpalette.setColor(disabled, QPalette.ColorRole.Base, QColor(palette.surface_alt))
    qpalette.setColor(disabled, QPalette.ColorRole.Highlight, QColor(palette.disabled_bg))
    return qpalette


_ACTIVE_PALETTE: ThemePalette = DARK_PALETTE


def active_palette() -> ThemePalette:
    """Return the palette currently applied to the application."""
    return _ACTIVE_PALETTE


def resolve_palette(mode: ThemeMode) -> ThemePalette:
    """Resolve a user-facing theme mode to a concrete light/dark palette."""
    if mode == "dark":
        return DARK_PALETTE
    if mode == "light":
        return LIGHT_PALETTE
    app = QApplication.instance()
    if isinstance(app, QApplication) and app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
        return DARK_PALETTE
    return LIGHT_PALETTE


def apply_theme(app: QApplication, mode: ThemeMode = DEFAULT_THEME_MODE) -> ThemePalette:
    """Apply the requested theme to the whole application."""
    global _ACTIVE_PALETTE

    palette = resolve_palette(mode)
    _ACTIVE_PALETTE = palette
    app.setStyle("Fusion")
    if mode == "system":
        app.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
    else:
        app.styleHints().setColorScheme(
            Qt.ColorScheme.Dark if palette.is_dark else Qt.ColorScheme.Light
        )
    app.setPalette(_build_qpalette(palette))
    app.setStyleSheet(build_stylesheet(palette))
    return palette


def apply_window_frame(widget: QWidget) -> bool:
    """Tint the native window caption/border to match the active theme."""
    palette = active_palette()
    return apply_caption_colors(
        widget,
        background=palette.window_bg,
        text=palette.text_strong,
        dark=palette.is_dark,
    )


def _settings() -> QSettings:
    return QSettings("Mugitus", "Mugitus")


def load_theme_mode(settings: QSettings | None = None) -> ThemeMode:
    """Read the persisted theme mode, falling back to the dark default."""
    store = settings if settings is not None else _settings()
    raw = store.value(THEME_SETTING_KEY, DEFAULT_THEME_MODE)
    if raw == "light":
        return "light"
    if raw == "dark":
        return "dark"
    if raw == "system":
        return "system"
    return DEFAULT_THEME_MODE


def save_theme_mode(mode: ThemeMode, settings: QSettings | None = None) -> None:
    """Persist the selected theme mode."""
    store = settings if settings is not None else _settings()
    store.setValue(THEME_SETTING_KEY, mode)
    store.sync()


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
