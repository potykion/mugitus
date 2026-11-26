"""Mugitus — desktop app for syncing multiple git repositories."""

from __future__ import annotations

from mugitus.app import run

__all__ = ["__version__", "main", "run"]
__version__ = "0.1.0"


def main() -> None:
    raise SystemExit(run())
