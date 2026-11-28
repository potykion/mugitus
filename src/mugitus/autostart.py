"""Windows login autostart via HKCU Run registry key."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from mugitus.paths import app_data_dir

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Mugitus"


def is_supported() -> bool:
    return sys.platform == "win32"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def installed_exe_path() -> Path:
    """Stable per-user path used for login autostart (survives Desktop renames)."""
    return app_data_dir() / "mugitus.exe"


def launch_command() -> str:
    """Return the command written into the Run key."""
    if is_frozen():
        return f'"{installed_exe_path().resolve()}"'
    return f'"{Path(sys.executable).resolve()}" -m mugitus'


def ensure_installed_exe() -> Path:
    """Copy the running frozen exe into AppData when needed."""
    dest = installed_exe_path()
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not is_frozen():
        return dest

    src = Path(sys.executable).resolve()
    if src == dest.resolve():
        return dest

    if (
        not dest.is_file()
        or dest.stat().st_size != src.stat().st_size
        or dest.stat().st_mtime_ns < src.stat().st_mtime_ns
    ):
        shutil.copy2(src, dest)
    return dest


def _read_run_value() -> str | None:
    if sys.platform != "win32":
        return None
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            value, _ = winreg.QueryValueEx(key, VALUE_NAME)
    except OSError:
        return None
    return str(value) if value else None


def _write_run_value(command: str) -> None:
    if sys.platform != "win32":
        raise RuntimeError("Launch at startup is only supported on Windows")
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        RUN_KEY,
        0,
        winreg.KEY_SET_VALUE,
    ) as key:
        winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command)


def _delete_run_value() -> None:
    if sys.platform != "win32":
        return
    import winreg

    with winreg.OpenKey(
        winreg.HKEY_CURRENT_USER,
        RUN_KEY,
        0,
        winreg.KEY_SET_VALUE,
    ) as key:
        try:
            winreg.DeleteValue(key, VALUE_NAME)
        except OSError:
            return


def is_enabled() -> bool:
    # Direct sys.platform check so mypy on non-Windows skips winreg.
    if sys.platform != "win32":
        return False
    return _read_run_value() is not None


def set_enabled(enabled: bool) -> None:
    """Enable or disable launch at Windows logon for the current user."""
    # Direct sys.platform check so mypy on non-Windows skips winreg.
    if sys.platform != "win32":
        raise RuntimeError("Launch at startup is only supported on Windows")

    if enabled:
        if is_frozen():
            ensure_installed_exe()
        _write_run_value(launch_command())
    else:
        _delete_run_value()


def sync_if_enabled() -> None:
    """Refresh AppData copy and Run command when autostart is already on.

    Fixes stale Desktop paths after re-download (`mugitus (1).exe`, etc.).
    Only runs for frozen builds so local `pytest` / `uv run` cannot rewrite
    a production Run entry to `python -m mugitus`.
    """
    if sys.platform != "win32" or not is_frozen() or not is_enabled():
        return
    ensure_installed_exe()
    _write_run_value(launch_command())
