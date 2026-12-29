"""Tests for launching a terminal in a repository directory."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from mugitus import terminal


def test_open_terminal_windows_prefers_windows_terminal(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo = str(tmp_path)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shutil, "which", lambda name: "wt.exe" if name == "wt" else None)

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(repo) is True

    popen.assert_called_once_with(
        ["wt.exe", "-d", repo],
        cwd=repo,
        creationflags=terminal._CREATE_NO_WINDOW,
    )


def test_open_terminal_windows_falls_back_to_powershell(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo = str(tmp_path / "O'Brien repo")
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: "powershell.exe" if name == "powershell" else None,
    )

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(repo) is True

    escaped = repo.replace("'", "''")
    popen.assert_called_once_with(
        ["powershell.exe", "-NoExit", "-Command", f"Set-Location -LiteralPath '{escaped}'"],
        cwd=repo,
        creationflags=terminal._CREATE_NEW_CONSOLE,
    )


def test_open_terminal_windows_falls_back_to_cmd(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo = str(tmp_path)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setenv("COMSPEC", r"C:\Windows\System32\cmd.exe")

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(repo) is True

    popen.assert_called_once_with(
        [r"C:\Windows\System32\cmd.exe", "/K", f'cd /d "{repo}"'],
        cwd=repo,
        creationflags=terminal._CREATE_NEW_CONSOLE,
    )


def test_open_terminal_windows_no_options(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.delenv("COMSPEC", raising=False)

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(str(tmp_path)) is False

    popen.assert_not_called()


def test_open_terminal_spawn_error_returns_false(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(shutil, "which", lambda name: "wt.exe" if name == "wt" else None)

    with patch.object(subprocess, "Popen", side_effect=OSError("boom")):
        assert terminal.open_terminal(str(tmp_path)) is False


def test_open_terminal_linux_uses_first_available(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo = str(tmp_path)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        shutil,
        "which",
        lambda name: "/usr/bin/konsole" if name == "konsole" else None,
    )

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(repo) is True

    popen.assert_called_once_with(["/usr/bin/konsole"], cwd=repo, creationflags=0)


def test_open_terminal_linux_without_emulator(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(shutil, "which", lambda name: None)

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(str(tmp_path)) is False

    popen.assert_not_called()


def test_open_terminal_macos(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    repo = str(tmp_path)
    monkeypatch.setattr(sys, "platform", "darwin")

    with patch.object(subprocess, "Popen") as popen:
        assert terminal.open_terminal(repo) is True

    popen.assert_called_once_with(["open", "-a", "Terminal", repo], cwd=repo, creationflags=0)
