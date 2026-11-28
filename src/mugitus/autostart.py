"""Windows login autostart via HKCU Run registry key."""

from __future__ import annotations

import sys
from pathlib import Path

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Mugitus"


def is_supported() -> bool:
    return sys.platform == "win32"


def launch_command() -> str:
    """Return the command written into the Run key."""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    return f'"{Path(sys.executable).resolve()}" -m mugitus'


def is_enabled() -> bool:
    # Direct sys.platform check so mypy on non-Windows skips winreg.
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, VALUE_NAME)
    except OSError:
        return False
    return bool(value)


def set_enabled(enabled: bool) -> None:
    """Enable or disable launch at Windows logon for the current user."""
    # Direct sys.platform check so mypy on non-Windows skips winreg.
    if sys.platform != "win32":
        raise RuntimeError("Launch at startup is only supported on Windows")

    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        RUN_KEY,
        0,
        winreg.KEY_SET_VALUE,
    ) as key:
        if enabled:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, launch_command())
        else:
            try:
                winreg.DeleteValue(key, VALUE_NAME)
            except OSError:
                return
