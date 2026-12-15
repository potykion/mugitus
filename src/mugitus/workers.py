"""Background workers for git operations."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from mugitus.gitops.service import GitResult, fetch_status, pull, push
from mugitus.updater import UpdateError, check_for_update, download_latest_release, install_update


class WorkerSignals(QObject):
    status_ready = Signal(int, object, bool)  # repo_id, RepoStatus, silent
    action_finished = Signal(int, object)  # repo_id, GitResult
    update_check_finished = Signal(bool, str)  # update_available, latest_version_or_error
    update_progress = Signal(int, int, str)  # downloaded, total, message
    update_finished = Signal(bool, str)  # success, message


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


class UpdateCheckWorker(QRunnable):
    def __init__(self, signals: WorkerSignals) -> None:
        super().__init__()
        self.signals = signals
        self.setAutoDelete(True)

    @Slot()
    def run(self) -> None:
        try:
            available, latest = check_for_update()
            self.signals.update_check_finished.emit(available, latest)
        except UpdateError as exc:
            self.signals.update_check_finished.emit(False, str(exc))


class UpdateDownloadWorker(QRunnable):
    def __init__(self, signals: WorkerSignals) -> None:
        super().__init__()
        self.signals = signals
        self.setAutoDelete(True)

    @Slot()
    def run(self) -> None:
        try:

            def progress(downloaded: int, total: int, message: str = "") -> None:
                self.signals.update_progress.emit(downloaded, total, message)

            downloaded = download_latest_release(progress)
            size = downloaded.stat().st_size
            self.signals.update_progress.emit(size, size, "Installing...")
            install_update(downloaded)
            self.signals.update_finished.emit(True, "Update installed, restarting...")
        except (UpdateError, OSError) as exc:
            self.signals.update_finished.emit(False, str(exc))
