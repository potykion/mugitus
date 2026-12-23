"""PySide6 application entry and main window."""

from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QPoint, QRectF, QSize, Qt, QThreadPool, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QColor,
    QDesktopServices,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from mugitus import autostart
from mugitus._version import __version__
from mugitus.db.session import SessionFactory, get_session, init_db
from mugitus.db.store import (
    add_repository,
    list_repositories,
    remove_repository,
    reorder_repositories,
    update_counts,
)
from mugitus.gitops.service import (
    GitError,
    GitResult,
    RepoStatus,
    delete_working_path,
    is_git_repo,
    list_changed_files,
)
from mugitus.theme import (
    ThemeMode,
    active_palette,
    apply_theme,
    apply_window_frame,
    load_theme_mode,
    save_theme_mode,
    set_widget_role,
)
from mugitus.updater import consume_update_failure
from mugitus.widgets.repo_list import RepoListContainer
from mugitus.widgets.repo_row import BusyAction, RepoRowWidget
from mugitus.widgets.spinner import ButtonBusySpinner, paint_progress_ring
from mugitus.workers import (
    ActionWorker,
    StatusWorker,
    UpdateCheckWorker,
    UpdateDownloadWorker,
    WorkerSignals,
)

LOCAL_POLL_INTERVAL_MS = 30_000
STATUS_MAX_LENGTH = 300


def _single_line_status(message: str, limit: int = STATUS_MAX_LENGTH) -> str:
    """Collapse git multi-line output into one bounded status-bar line."""
    text = " ".join(message.split())
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


class MainWindow(QMainWindow):
    def __init__(self, session_factory: SessionFactory | None = None) -> None:
        super().__init__()
        self.setWindowTitle(f"Mugitus v{__version__}")
        self.setMinimumSize(800, 480)

        self._session_factory = session_factory or init_db()
        self._pool = QThreadPool.globalInstance()
        self._signals = WorkerSignals()
        self._rows: dict[int, RepoRowWidget] = {}
        self._pending_checks = 0
        self._pending_updates = 0
        self._update_all_ids: set[int] = set()
        self._update_all_total = 0
        self._update_all_succeeded = 0
        self._update_all_failed = 0
        self._update_all_up_to_date = 0

        self._signals.status_ready.connect(self._on_status_ready)
        self._signals.action_finished.connect(self._on_action_finished)
        self._signals.update_check_finished.connect(self._on_update_check_finished)
        self._signals.update_progress.connect(self._on_update_progress)
        self._signals.update_finished.connect(self._on_update_finished)

        central = QWidget(self)
        central.setObjectName("centralRoot")
        layout = QVBoxLayout(central)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        header.setSpacing(10)

        brand = QVBoxLayout()
        brand.setSpacing(0)
        self.brand_title = QLabel("Mugitus")
        self.brand_title.setObjectName("brandTitle")
        self.brand_subtitle = QLabel(f"Keep local git repositories in sync · v{__version__}")
        self.brand_subtitle.setObjectName("brandSubtitle")
        brand.addWidget(self.brand_title)
        brand.addWidget(self.brand_subtitle)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.add_button = QPushButton("Add Repository")
        self.add_button.setObjectName("addRepoButton")
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.check_button = QPushButton("Check for Updates")
        self.check_button.setObjectName("checkUpdatesButton")
        self.check_button.setCursor(Qt.CursorShape.PointingHandCursor)
        palette = active_palette()
        self._check_spinner = ButtonBusySpinner(self.check_button, color=palette.spinner_check)
        self.update_all_button = QPushButton("Update All")
        self.update_all_button.setObjectName("updateAllButton")
        self.update_all_button.setToolTip("Pull incoming changes for all repositories")
        self.update_all_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._update_all_spinner = ButtonBusySpinner(
            self.update_all_button, color=palette.on_primary
        )
        toolbar.addWidget(self.check_button)
        toolbar.addWidget(self.update_all_button)
        toolbar.addWidget(self.add_button)

        header.addLayout(brand, stretch=1)
        header.addLayout(toolbar)

        self.empty_label = QLabel(
            "No repositories yet.\nClick Add Repository to choose a local git folder."
        )
        self.empty_label.setObjectName("emptyLabel")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.list_container = RepoListContainer()
        self.list_container.order_changed.connect(self._on_order_changed)

        self.repo_scroll = QScrollArea()
        self.repo_scroll.setObjectName("repoScroll")
        self.repo_scroll.setWidgetResizable(True)
        self.repo_scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self.repo_scroll.setWidget(self.list_container)

        layout.addLayout(header)
        layout.addWidget(self.empty_label)
        layout.addWidget(self.repo_scroll, stretch=1)

        self.setCentralWidget(central)
        self.setStatusBar(QStatusBar(self))

        self.status_label = QLabel("")
        self.status_label.setObjectName("statusLabel")
        self.status_label.setWordWrap(False)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Ignored,
            QSizePolicy.Policy.Fixed,
        )
        self.status_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.status_label.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.status_label.customContextMenuRequested.connect(self._show_status_context_menu)
        self.statusBar().addPermanentWidget(self.status_label)

        self.version_label = QLabel(f"v{__version__}")
        self.version_label.setObjectName("versionLabel")
        self.statusBar().addPermanentWidget(self.version_label)

        self._status_clear_timer = QTimer(self)
        self._status_clear_timer.setSingleShot(True)
        self._status_clear_timer.timeout.connect(self.status_label.clear)

        self.add_button.clicked.connect(self._on_add_repository)
        self.check_button.clicked.connect(self._on_check_updates)
        self.update_all_button.clicked.connect(self._on_update_all)

        self._setup_menu()

        self._local_poll_timer = QTimer(self)
        self._local_poll_timer.setInterval(LOCAL_POLL_INTERVAL_MS)
        self._local_poll_timer.timeout.connect(self._poll_local_changes)

        self._reload_rows()
        self._local_poll_timer.start()
        self._on_check_updates()

    def _setup_menu(self) -> None:
        settings_menu = self.menuBar().addMenu("&Settings")

        self._theme_mode: ThemeMode = load_theme_mode()
        self._theme_actions: dict[ThemeMode, QAction] = {}
        self._theme_group = QActionGroup(self)
        self._theme_group.setExclusive(True)
        theme_menu = settings_menu.addMenu("Theme")
        theme_menu.setObjectName("themeMenu")
        theme_options: tuple[tuple[ThemeMode, str], ...] = (
            ("light", "Light"),
            ("dark", "Dark"),
            ("system", "System"),
        )
        for mode, label in theme_options:
            action = QAction(label, self)
            action.setObjectName(f"theme{mode.capitalize()}Action")
            action.setCheckable(True)
            action.setChecked(mode == self._theme_mode)
            action.triggered.connect(
                lambda _checked=False, selected=mode: self._on_theme_selected(selected)
            )
            self._theme_group.addAction(action)
            theme_menu.addAction(action)
            self._theme_actions[mode] = action
        self.theme_light_action = self._theme_actions["light"]
        self.theme_dark_action = self._theme_actions["dark"]
        self.theme_system_action = self._theme_actions["system"]

        settings_menu.addSeparator()

        self.launch_at_startup_action = QAction("Launch at Windows startup", self)
        self.launch_at_startup_action.setObjectName("launchAtStartupAction")
        self.launch_at_startup_action.setCheckable(True)
        supported = autostart.is_supported()
        self.launch_at_startup_action.setEnabled(supported)
        if supported:
            self.launch_at_startup_action.setChecked(autostart.is_enabled())
            self.launch_at_startup_action.toggled.connect(self._on_launch_at_startup_toggled)
        else:
            self.launch_at_startup_action.setToolTip("Only available on Windows")
        settings_menu.addAction(self.launch_at_startup_action)

        settings_menu.addSeparator()

        self.check_app_updates_action = QAction("Check for App Updates...", self)
        self.check_app_updates_action.setObjectName("checkAppUpdatesAction")
        self.check_app_updates_action.triggered.connect(self._on_check_app_updates)
        settings_menu.addAction(self.check_app_updates_action)

        self.about_action = QAction("About Mugitus", self)
        self.about_action.setObjectName("aboutAction")
        self.about_action.triggered.connect(self._on_about)
        settings_menu.addAction(self.about_action)

        self.update_app_action = QAction("Update App", self)
        self.update_app_action.setObjectName("updateAppAction")
        self.update_app_action.setEnabled(False)
        self.update_app_action.triggered.connect(self._on_update_app)
        self.menuBar().addAction(self.update_app_action)

        self._update_spinner_angle = 0.0
        self._update_spinner_timer = QTimer(self)
        self._update_spinner_timer.setInterval(16)
        self._update_spinner_timer.timeout.connect(self._tick_update_spinner)

    def _on_about(self) -> None:
        QMessageBox.about(
            self,
            "About Mugitus",
            f"Mugitus v{__version__}\n\n"
            "Desktop app for syncing multiple git repositories.\n"
            "https://github.com/potykion/mugitus",
        )

    def _on_theme_selected(self, mode: ThemeMode) -> None:
        self._theme_actions[mode].setChecked(True)
        if mode == self._theme_mode:
            return
        self._theme_mode = mode
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, mode)
        save_theme_mode(mode)
        self._refresh_theme_widgets()
        apply_window_frame(self)
        self.show_status(f"Theme: {mode.capitalize()}", 2500)

    def _refresh_theme_widgets(self) -> None:
        palette = active_palette()
        self._check_spinner.set_color(palette.spinner_check)
        self._update_all_spinner.set_color(palette.on_primary)
        for row in self._rows.values():
            row.apply_theme()

    def _on_launch_at_startup_toggled(self, checked: bool) -> None:
        try:
            autostart.set_enabled(checked)
        except OSError as exc:
            self.launch_at_startup_action.blockSignals(True)
            self.launch_at_startup_action.setChecked(autostart.is_enabled())
            self.launch_at_startup_action.blockSignals(False)
            QMessageBox.warning(self, "Launch at startup", str(exc))
            return
        message = "Will launch at Windows startup" if checked else "Removed from Windows startup"
        self.show_status(message, 4000)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        apply_window_frame(self)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self._poll_local_changes()

    def raise_window(self) -> None:
        """Restore and activate the window (single-instance second launch)."""
        state = self.windowState()
        state &= ~Qt.WindowState.WindowMinimized
        self.setWindowState(state)
        self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _reload_rows(self) -> None:
        self.list_container.clear_rows()
        self._rows.clear()

        with get_session(self._session_factory) as session:
            repos = list_repositories(session)
            snapshots = [
                (
                    repo.id,
                    repo.name,
                    repo.path,
                    repo.ahead_count,
                    repo.behind_count,
                    repo.changed_count,
                )
                for repo in repos
            ]

        for repo_id, name, path, ahead, behind, changed in snapshots:
            self._add_row(repo_id, name, path, ahead=ahead, behind=behind, changed=changed)

        self._update_empty_state()

    def _add_row(
        self,
        repo_id: int,
        name: str,
        path: str,
        *,
        ahead: int,
        behind: int,
        changed: int,
    ) -> None:
        row = RepoRowWidget(repo_id, name, path, ahead=ahead, behind=behind, changed=changed)
        row.pull_clicked.connect(self._on_pull)
        row.push_clicked.connect(self._on_push)
        row.check_clicked.connect(self._on_check_one)
        row.remove_clicked.connect(self._on_remove)
        row.changes_clicked.connect(self._on_changes_clicked)
        self.list_container.add_row(row)
        self._rows[repo_id] = row

    def _update_empty_state(self) -> None:
        empty = len(self._rows) == 0
        self.empty_label.setVisible(empty)
        self.repo_scroll.setVisible(not empty)
        updating = self._pending_updates > 0
        self.check_button.setEnabled(not empty and not updating)
        self.update_all_button.setEnabled(not empty)

    def _on_order_changed(self, ordered_ids: object) -> None:
        assert isinstance(ordered_ids, list)
        ids = [int(repo_id) for repo_id in ordered_ids]
        with get_session(self._session_factory) as session:
            reorder_repositories(session, ids)
        self.show_status("Order saved", 2000)

    def _on_add_repository(self) -> None:
        selected = QFileDialog.getExistingDirectory(self, "Select Git Repository")
        if not selected:
            return

        path = Path(selected)
        if not is_git_repo(path):
            QMessageBox.warning(
                self,
                "Not a Git repository",
                f"The selected folder is not a Git repository:\n{path}",
            )
            return

        with get_session(self._session_factory) as session:
            repo = add_repository(session, path)
            repo_id, name, repo_path, ahead, behind, changed = (
                repo.id,
                repo.name,
                repo.path,
                repo.ahead_count,
                repo.behind_count,
                repo.changed_count,
            )

        if repo_id in self._rows:
            self.show_status(f"Already added: {name}", 4000)
            return

        self._add_row(repo_id, name, repo_path, ahead=ahead, behind=behind, changed=changed)
        self._update_empty_state()
        self.show_status(f"Added {name}", 4000)
        self._start_status_check(repo_id, Path(repo_path), fetch=True)

    def _on_remove(self, repo_id: int) -> None:
        with get_session(self._session_factory) as session:
            remove_repository(session, repo_id)

        row = self._rows.pop(repo_id, None)
        if row is not None:
            self.list_container.remove_row(row)
            row.deleteLater()
        self._update_empty_state()
        self.show_status("Repository removed", 3000)

    def _on_check_updates(self) -> None:
        if not self._rows or self._pending_checks > 0 or self._pending_updates > 0:
            return
        self.show_status("Checking remotes…")
        self._check_spinner.start(keep_text=True)
        self._pending_checks = len(self._rows)
        for repo_id, row in self._rows.items():
            row.set_busy(True, action="check")
            row.clear_error()
            self._start_status_check(repo_id, Path(row.repo_path), fetch=True)

    def _on_update_all(self) -> None:
        """Pull incoming changes for every repository that is behind its upstream."""
        if not self._rows or self._pending_updates > 0:
            return
        if self._pending_checks > 0:
            self.show_status("Wait for the remote check to finish", 4000)
            return

        targets = [
            repo_id
            for repo_id, row in self._rows.items()
            if not row.is_busy and row.behind_count > 0
        ]
        self._update_all_up_to_date = sum(
            1 for row in self._rows.values() if not row.is_busy and row.behind_count == 0
        )
        if not targets:
            self.show_status("All repositories are up to date", 4000)
            return

        self._update_all_ids = set(targets)
        self._update_all_total = len(targets)
        self._update_all_succeeded = 0
        self._update_all_failed = 0
        self._pending_updates = len(targets)
        self.check_button.setEnabled(False)
        self._update_all_spinner.start(keep_text=True)
        for repo_id in targets:
            self._start_action(repo_id, "pull")
        self.show_status(f"Updating {len(targets)} repositories…")

    def _finish_update_all(self) -> None:
        self._update_all_spinner.stop()
        has_rows = bool(self._rows)
        self.check_button.setEnabled(has_rows)
        self.update_all_button.setEnabled(has_rows)
        if self._update_all_failed:
            summary = (
                f"Update finished: {self._update_all_succeeded} updated, "
                f"{self._update_all_failed} failed"
            )
        else:
            summary = f"Update finished: {self._update_all_succeeded} updated"
        if self._update_all_up_to_date:
            summary += f", {self._update_all_up_to_date} already up to date"
        self.show_status(summary, 6000)

    def _on_update_all_progress(self) -> None:
        completed = self._update_all_succeeded + self._update_all_failed
        self.show_status(f"Updating repositories… {completed}/{self._update_all_total}")

    def _on_check_app_updates(self) -> None:
        """Trigger app update check from menu."""
        self._start_update_check()

    def _on_update_app(self) -> None:
        """Download and install the available app update."""
        self.update_app_action.setEnabled(False)
        self.check_app_updates_action.setEnabled(False)
        self._start_update_spinner()
        self.show_status("Downloading update…")
        worker = UpdateDownloadWorker(self._signals)
        self._pool.start(worker)

    def _start_update_check(self) -> None:
        self.update_app_action.setEnabled(False)
        self.check_app_updates_action.setEnabled(False)
        self._start_update_spinner()
        self.show_status("Checking for app updates…")
        worker = UpdateCheckWorker(self._signals)
        self._pool.start(worker)

    def _start_update_spinner(self) -> None:
        self._update_spinner_angle = 0.0
        self._tick_update_spinner()
        self._update_spinner_timer.start()

    def _stop_update_spinner(self) -> None:
        self._update_spinner_timer.stop()
        self.update_app_action.setIcon(QIcon())
        self._update_spinner_angle = 0.0

    def _tick_update_spinner(self) -> None:
        self._update_spinner_angle = (self._update_spinner_angle + 8.0) % 360.0
        pixmap = QPixmap(14, 14)
        pixmap.fill(Qt.GlobalColor.transparent)
        paint_progress_ring(
            QPainter(pixmap),
            QRectF(0, 0, 14, 14),
            angle=self._update_spinner_angle,
            color=QColor(active_palette().spinner_check),
            pen_width=2.0,
        )
        self.update_app_action.setIcon(QIcon(pixmap))

    def _on_update_check_finished(self, available: bool, message: str) -> None:
        self._stop_update_spinner()
        self.check_app_updates_action.setEnabled(True)
        if available:
            self.show_status(f"Update available: {message}", 6000)
            self.update_app_action.setEnabled(True)
            self.update_app_action.setText(f"Update to {message}")
        else:
            self.show_status(message, 4000)
            self.update_app_action.setEnabled(False)
            self.update_app_action.setText("Update App")

    def _on_update_progress(self, downloaded: int, total: int, message: str) -> None:
        if total > 0:
            pct = int(downloaded * 100 / total)
            self.show_status(f"{message} ({pct}%)")
        else:
            self.show_status(message)

    def _on_update_finished(self, success: bool, message: str) -> None:
        self._stop_update_spinner()
        self.check_app_updates_action.setEnabled(True)
        self.update_app_action.setEnabled(True)
        self.update_app_action.setText("Update App")
        if success:
            self.show_status(message, 3000)
            # install_update() scheduled the replacement; quit so Windows releases
            # the running exe and the batch script can swap it.
            QTimer.singleShot(100, self.close)
        else:
            QMessageBox.warning(self, "Update Failed", message)
            self.show_status("Update failed", 5000)

    def show_status(self, message: str, timeout: int = 0) -> None:
        text = _single_line_status(message)
        self.status_label.setText(text)
        self._status_clear_timer.stop()
        if timeout > 0:
            self._status_clear_timer.start(timeout)
        self.statusBar().showMessage(text, timeout)

    def _show_status_context_menu(self, position: QPoint) -> None:
        menu = QMenu(self)
        copy_action = menu.addAction("Copy")
        copy_action.triggered.connect(self._copy_status)
        menu.exec(self.status_label.mapToGlobal(position))

    def _copy_status(self) -> None:
        QApplication.clipboard().setText(self.status_label.text())

    def _on_check_one(self, repo_id: int) -> None:
        row = self._rows.get(repo_id)
        if row is None or row.is_busy:
            return
        row.set_busy(True, action="check")
        row.clear_error()
        self.show_status(f"Checking {row.name_label.text()}…")
        self._pending_checks += 1
        self._check_spinner.start(keep_text=True)
        self._start_status_check(repo_id, Path(row.repo_path), fetch=True)

    def _on_pull(self, repo_id: int) -> None:
        self._start_action(repo_id, "pull")

    def _on_push(self, repo_id: int) -> None:
        self._start_action(repo_id, "push")

    def _on_changes_clicked(self, repo_id: int) -> None:
        row = self._rows.get(repo_id)
        if row is None:
            return

        path = Path(row.repo_path)
        try:
            files = list_changed_files(path)
        except GitError as exc:
            QMessageBox.warning(self, "Changes", str(exc))
            return

        if not files:
            QMessageBox.information(self, "Changes", "Working tree is clean.")
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(f"Changes — {row.name_label.text()}")
        dialog.resize(480, 360)
        layout = QVBoxLayout(dialog)
        listing = QListWidget(dialog)
        listing.setToolTip("Double-click to open in the default editor; press Delete to remove")
        listing.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        listing.addItems(files)
        listing.itemActivated.connect(lambda item, repo=path: self._open_changed_file(repo, item))
        layout.addWidget(listing)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        delete_button = buttons.addButton("Delete", QDialogButtonBox.ButtonRole.ActionRole)
        delete_button.setObjectName("deleteChangesButton")
        delete_button.setToolTip("Delete selected files from disk")
        delete_button.setEnabled(False)
        set_widget_role(delete_button, "deleteAction")
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        deleted_any = False

        def selected_names() -> list[str]:
            return [item.text().strip() for item in listing.selectedItems() if item.text().strip()]

        def sync_delete_button() -> None:
            delete_button.setEnabled(bool(listing.selectedItems()))

        def delete_selected() -> None:
            nonlocal deleted_any
            names = selected_names()
            if not names:
                return
            deleted, errors = self._delete_changed_files(dialog, path, names)
            if deleted:
                deleted_any = True
                try:
                    remaining = list_changed_files(path)
                except GitError as exc:
                    QMessageBox.warning(dialog, "Changes", str(exc))
                    remaining = []
                listing.clear()
                listing.addItems(remaining)
            if errors:
                QMessageBox.warning(
                    dialog, "Delete files", "Could not delete:\n\n" + "\n".join(errors)
                )

        listing.itemSelectionChanged.connect(sync_delete_button)
        delete_button.clicked.connect(delete_selected)
        delete_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Delete), listing)
        delete_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        delete_shortcut.activated.connect(delete_selected)

        _ = dialog.winId()
        apply_window_frame(dialog)
        dialog.exec()
        if deleted_any:
            self._start_status_check(repo_id, path, fetch=False, silent=True)

    def _delete_changed_files(
        self,
        parent: QWidget,
        repo_path: Path,
        relative_paths: list[str],
    ) -> tuple[int, list[str]]:
        """Delete selected paths after confirmation; return (deleted count, errors)."""
        if not relative_paths:
            return 0, []
        preview = "\n".join(relative_paths[:10])
        if len(relative_paths) > 10:
            preview += f"\n… and {len(relative_paths) - 10} more"
        answer = QMessageBox.question(
            parent,
            "Delete files",
            f"Delete {len(relative_paths)} item(s) from disk?\n\n"
            f"{preview}\n\nThis cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return 0, []
        deleted = 0
        errors: list[str] = []
        for relative in relative_paths:
            try:
                delete_working_path(repo_path, relative)
            except (GitError, OSError) as exc:
                errors.append(f"{relative}: {exc}")
            else:
                deleted += 1
        return deleted, errors

    def _open_changed_file(self, repo_path: Path, item: QListWidgetItem) -> None:
        """Open a changed file with the OS default application (e.g. VS Code)."""
        relative = item.text().strip()
        if not relative:
            return
        target = (repo_path / relative).resolve()
        if not target.exists():
            QMessageBox.warning(self, "Changes", f"File not found:\n{target}")
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):
            QMessageBox.warning(self, "Changes", f"Could not open:\n{target}")

    def _start_action(self, repo_id: int, action: str) -> None:
        row = self._rows.get(repo_id)
        if row is None or row.is_busy:
            return
        busy_action: BusyAction = "pull" if action == "pull" else "push"
        row.set_busy(True, action=busy_action)
        row.clear_error()
        self.show_status(f"{action.capitalize()} in progress…")
        worker = ActionWorker(repo_id, Path(row.repo_path), action, self._signals)
        self._pool.start(worker)

    def _poll_local_changes(self) -> None:
        """Refresh local changed/ahead counts without fetching remotes."""
        if not self._rows or self._pending_checks > 0:
            return
        for repo_id, row in self._rows.items():
            if row.is_busy:
                continue
            self._start_status_check(repo_id, Path(row.repo_path), fetch=False, silent=True)

    def _start_status_check(
        self,
        repo_id: int,
        path: Path,
        *,
        fetch: bool,
        silent: bool = False,
    ) -> None:
        worker = StatusWorker(
            repo_id,
            path,
            fetch=fetch,
            signals=self._signals,
            silent=silent,
        )
        self._pool.start(worker)

    def _on_status_ready(self, repo_id: int, status: object, silent: bool = False) -> None:
        assert isinstance(status, RepoStatus)
        row = self._rows.get(repo_id)
        if row is None:
            return

        if status.error:
            if not silent:
                row.set_error(status.error)
        else:
            row.clear_error()

        with get_session(self._session_factory) as session:
            update_counts(
                session,
                repo_id,
                ahead=status.ahead,
                behind=status.behind,
                changed=status.changed,
            )

        row.set_counts(ahead=status.ahead, behind=status.behind, changed=status.changed)
        row.set_origin(status.origin)

        if silent:
            return

        row.set_busy(False)

        if self._pending_checks > 0:
            self._pending_checks -= 1
            if self._pending_checks == 0:
                self._check_spinner.stop()
                self.show_status("Remote check finished", 4000)

    def _on_action_finished(self, repo_id: int, result: object) -> None:
        assert isinstance(result, GitResult)
        in_update_all = repo_id in self._update_all_ids
        if in_update_all:
            self._update_all_ids.discard(repo_id)
            self._pending_updates -= 1
            if result.ok:
                self._update_all_succeeded += 1
            else:
                self._update_all_failed += 1

        row = self._rows.get(repo_id)
        if row is None:
            if in_update_all and self._pending_updates == 0:
                self._finish_update_all()
            return

        if not result.ok:
            row.set_error(result.message)
            row.set_busy(False)
            if in_update_all:
                if self._pending_updates == 0:
                    self._finish_update_all()
                else:
                    self._on_update_all_progress()
            else:
                self.show_status(result.message, 6000)
            return

        status = result.status
        if status is not None:
            with get_session(self._session_factory) as session:
                update_counts(
                    session,
                    repo_id,
                    ahead=status.ahead,
                    behind=status.behind,
                    changed=status.changed,
                )
            row.set_counts(ahead=status.ahead, behind=status.behind, changed=status.changed)
            row.set_origin(status.origin)
            if status.error:
                row.set_error(status.error)
            else:
                row.clear_error()
        row.set_busy(False)
        if in_update_all:
            if self._pending_updates == 0:
                self._finish_update_all()
            else:
                self._on_update_all_progress()
        else:
            self.show_status(result.message, 5000)


APP_USER_MODEL_ID = "com.mugitus.app"


def _app_icon() -> QIcon:
    """Load multi-size icons so Windows keeps scale detail at taskbar sizes."""
    resources = Path(__file__).resolve().parent / "resources"
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        path = resources / f"mugitus-{size}.png"
        if path.is_file():
            icon.addFile(str(path), QSize(size, size))
    if icon.isNull():
        for name in ("mugitus.ico", "mugitus.png"):
            path = resources / name
            if path.is_file():
                return QIcon(str(path))
    return icon


def _set_windows_app_id(app_id: str = APP_USER_MODEL_ID) -> None:
    """Detach from python.exe taskbar grouping when running via uv/python."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except (AttributeError, OSError):
        return


def create_app(
    argv: list[str] | None = None,
    *,
    session_factory: SessionFactory | None = None,
    db_path: Path | None = None,
) -> tuple[QApplication, MainWindow]:
    _set_windows_app_id()
    with contextlib.suppress(OSError):
        autostart.sync_if_enabled()
    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication(argv or sys.argv)
    app.setApplicationVersion(__version__)
    apply_theme(app, load_theme_mode())
    icon = _app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    factory = session_factory
    if factory is None:
        factory = init_db(db_path=db_path)
    window = MainWindow(session_factory=factory)
    if not icon.isNull():
        window.setWindowIcon(icon)
    return app, window


def run(argv: list[str] | None = None, db_path: Path | None = None) -> int:
    from mugitus.single_instance import SingleInstanceGuard

    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(argv or sys.argv)
    app.setApplicationVersion(__version__)
    _set_windows_app_id()
    with contextlib.suppress(OSError):
        autostart.sync_if_enabled()
    apply_theme(app, load_theme_mode())
    icon = _app_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)

    guard = SingleInstanceGuard(app)
    if guard.is_running_elsewhere():
        # Another instance owns the window; it has been asked to raise it.
        return 0

    factory = init_db(db_path=db_path)
    window = MainWindow(session_factory=factory)
    if not icon.isNull():
        window.setWindowIcon(icon)

    if not guard.listen(window.raise_window):
        guard.close()
        return 0

    window.show()
    update_failure = consume_update_failure()
    if update_failure:
        window.show_status("Update failed", 8000)
        QMessageBox.warning(window, "Update Failed", update_failure)
    try:
        return app.exec()
    finally:
        guard.close()
