"""Background workers for git operations."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from mugitus.gitops.service import GitResult, fetch_status, pull, push


class WorkerSignals(QObject):
    status_ready = Signal(int, object, bool)  # repo_id, RepoStatus, silent
    action_finished = Signal(int, object)  # repo_id, GitResult


class StatusWorker(QRunnable):
    def __init__(
        self,
        repo_id: int,
        path: Path,
        *,
        fetch: bool,
        signals: WorkerSignals,
        silent: bool = False,
    ) -> None:
        super().__init__()
        self.repo_id = repo_id
        self.path = path
        self.fetch = fetch
        self.silent = silent
        self.signals = signals
        self.setAutoDelete(True)

    @Slot()
    def run(self) -> None:
        status = fetch_status(self.path, fetch=self.fetch)
        self.signals.status_ready.emit(self.repo_id, status, self.silent)


class ActionWorker(QRunnable):
    def __init__(self, repo_id: int, path: Path, action: str, signals: WorkerSignals) -> None:
        super().__init__()
        self.repo_id = repo_id
        self.path = path
        self.action = action
        self.signals = signals
        self.setAutoDelete(True)

    @Slot()
    def run(self) -> None:
        result: GitResult
        if self.action == "push":
            result = push(self.path)
        elif self.action == "pull":
            result = pull(self.path)
        else:
            result = GitResult(ok=False, message=f"Unknown action: {self.action}")
        self.signals.action_finished.emit(self.repo_id, result)
