"""Open a native terminal window in a repository directory."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

_CREATE_NEW_CONSOLE: int = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
_CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_LINUX_TERMINALS = (
    "x-terminal-emulator",
    "gnome-terminal",
    "konsole",
    "xfce4-terminal",
    "kitty",
    "alacritty",
    "xterm",
)


def _spawn(command: list[str], cwd: str, *, creationflags: int = 0) -> bool:
    try:
        subprocess.Popen(command, cwd=cwd, creationflags=creationflags)
    except OSError:
        return False
    return True


def _windows_command(path: str) -> tuple[list[str], int] | None:
    wt = shutil.which("wt")
    if wt is not None:
        return [wt, "-d", path], _CREATE_NO_WINDOW

    powershell = shutil.which("powershell") or shutil.which("pwsh")
    if powershell is not None:
        escaped = path.replace("'", "''")
        command = [powershell, "-NoExit", "-Command", f"Set-Location -LiteralPath '{escaped}'"]
        return command, _CREATE_NEW_CONSOLE

    comspec = os.environ.get("COMSPEC") or shutil.which("cmd")
    if comspec is not None:
        return [comspec, "/K", f'cd /d "{path}"'], _CREATE_NEW_CONSOLE
    return None


def _open_windows(path: str) -> bool:
    prepared = _windows_command(path)
    if prepared is None:
        return False
    command, flags = prepared
    return _spawn(command, path, creationflags=flags)


def _open_linux(path: str) -> bool:
    for name in _LINUX_TERMINALS:
        exe = shutil.which(name)
        if exe is not None:
            return _spawn([exe], path)
    return False


def open_terminal(path: str) -> bool:
    """Launch a terminal window with its working directory set to `path`."""
    if sys.platform == "win32":
        return _open_windows(path)
    if sys.platform == "darwin":
        return _spawn(["open", "-a", "Terminal", path], path)
    return _open_linux(path)
