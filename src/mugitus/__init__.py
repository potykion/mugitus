"""Mugitus — desktop app for syncing multiple git repositories."""

from __future__ import annotations

from mugitus._version import __version__
from mugitus.app import run

__all__ = ["__version__", "main", "run"]


def main() -> None:
    raise SystemExit(run())
