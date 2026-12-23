"""Windows DWM title-bar tint helpers (Windows 11+)."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QWidget

# dwmapi.h — available since Windows 11 (build 22000+)
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_BORDER_COLOR = 34
_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36

_CAPTION_BG = "#eef2f6"
_CAPTION_TEXT = "#0f172a"


def hex_to_colorref(color: str) -> int:
    """Convert ``#RRGGBB`` to a Win32 COLORREF (0x00BBGGRR)."""
    value = color.removeprefix("#")
    if len(value) != 6:
        raise ValueError(f"Expected #RRGGBB color, got {color!r}")
    red = int(value[0:2], 16)
    green = int(value[2:4], 16)
    blue = int(value[4:6], 16)
    return red | (green << 8) | (blue << 16)


def apply_caption_colors(
    widget: QWidget,
    *,
    background: str = _CAPTION_BG,
    text: str = _CAPTION_TEXT,
    border: str | None = None,
    dark: bool = False,
) -> bool:
    """Tint the native caption/border to match the app background.

    Returns ``True`` when DWM accepted the attributes (typically Windows 11+).
    On other platforms / older Windows this is a no-op and returns ``False``.
    """
    if sys.platform != "win32":
        return False

    import ctypes
    from ctypes import byref, c_int, sizeof
    from ctypes.wintypes import DWORD, HWND

    hwnd = HWND(int(widget.winId()))
    if not hwnd:
        return False

    border_color = background if border is None else border

    # WinDLL (not windll) so mypy on non-Windows CI accepts the import.
    dwm = ctypes.WinDLL("dwmapi")
    ok = True

    # Keep the native title bar in sync with the selected app theme.
    dark_mode = c_int(1 if dark else 0)
    dark_attr = c_int(_DWMWA_USE_IMMERSIVE_DARK_MODE)
    if int(dwm.DwmSetWindowAttribute(hwnd, dark_attr, byref(dark_mode), sizeof(dark_mode))) != 0:
        ok = False

    attributes = (
        (_DWMWA_CAPTION_COLOR, hex_to_colorref(background)),
        (_DWMWA_BORDER_COLOR, hex_to_colorref(border_color)),
        (_DWMWA_TEXT_COLOR, hex_to_colorref(text)),
    )
    for attribute, color in attributes:
        value = DWORD(color)
        result = int(dwm.DwmSetWindowAttribute(hwnd, c_int(attribute), byref(value), sizeof(value)))
        if result != 0:
            ok = False
    return ok
