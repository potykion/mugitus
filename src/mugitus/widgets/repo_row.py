"""Single repository row in the main list."""

from __future__ import annotations

from typing import Literal

from PySide6.QtCore import QEvent, QMimeData, QObject, QPoint, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QDrag, QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
)

from mugitus.gitops.service import RemoteHost, browse_url_for_remote, remote_host_kind
from mugitus.icons import svg_icon
from mugitus.terminal import open_terminal
from mugitus.theme import active_palette, set_has_commits, set_widget_role
from mugitus.widgets.spinner import ButtonBusySpinner

BusyAction = Literal["pull", "push", "check"]
REPO_ID_MIME = "application/x-mugitus-repo-id"
_LINK_BUTTON_HEIGHT = 24
_LINK_BUTTON_WIDTH = 26
_LINK_ICON_SIZE = QSize(16, 16)


class RepoRowWidget(QFrame):
    push_clicked = Signal(int)
    pull_clicked = Signal(int)
    check_clicked = Signal(int)
    remove_clicked = Signal(int)
    changes_clicked = Signal(int)

    def __init__(
        self,
        repo_id: int,
        name: str,
        path: str,
        *,
        ahead: int = 0,
        behind: int = 0,
        changed: int = 0,
        origin: str | None = None,
        parent: QFrame | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo_id = repo_id
        self._repo_path = path
        self._origin_url: str | None = None
        self._origin_browse: str | None = None
        self._origin_host: RemoteHost | None = None
        self._ahead = 0
        self._behind = 0
        self._changed = 0
        self._busy_action: BusyAction | None = None
        self._drag_start: QPoint | None = None
        self.setObjectName(f"repoRow_{repo_id}")
        self.setFrameShape(QFrame.Shape.NoFrame)
        set_widget_role(self, "repoCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(3)

        main = QHBoxLayout()
        main.setSpacing(8)
        main.setContentsMargins(0, 0, 0, 0)

        self.drag_handle = QLabel("⠿")
        self.drag_handle.setObjectName(f"dragHandle_{repo_id}")
        self.drag_handle.setToolTip("Drag to reorder")
        self.drag_handle.setCursor(Qt.CursorShape.SizeAllCursor)
        self.drag_handle.setFixedWidth(16)
        self.drag_handle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        set_widget_role(self.drag_handle, "dragHandle")
        self.drag_handle.installEventFilter(self)

        self.name_label = QLabel(name)
        self.name_label.setObjectName(f"repoName_{repo_id}")
        set_widget_role(self.name_label, "repoName")

        links = QHBoxLayout()
        links.setSpacing(4)
        links.setContentsMargins(0, 0, 0, 0)

        self.folder_button = QPushButton()
        self.folder_button.setObjectName(f"folderButton_{repo_id}")
        self.folder_button.setToolTip(f"Open in file manager\n{path}")
        self.folder_button.setIconSize(_LINK_ICON_SIZE)
        set_widget_role(self.folder_button, "linkAction")

        self.terminal_button = QPushButton()
        self.terminal_button.setObjectName(f"terminalButton_{repo_id}")
        self.terminal_button.setToolTip(f"Open terminal\n{path}")
        self.terminal_button.setIconSize(_LINK_ICON_SIZE)
        set_widget_role(self.terminal_button, "linkAction")

        self.github_button = QPushButton()
        self.github_button.setObjectName(f"githubButton_{repo_id}")
        self.github_button.setIconSize(_LINK_ICON_SIZE)
        set_widget_role(self.github_button, "linkAction")
        self.github_button.setVisible(False)

        self.bitbucket_button = QPushButton()
        self.bitbucket_button.setObjectName(f"bitbucketButton_{repo_id}")
        self.bitbucket_button.setIconSize(_LINK_ICON_SIZE)
        set_widget_role(self.bitbucket_button, "linkAction")
        self.bitbucket_button.setVisible(False)

        self.web_button = QPushButton()
        self.web_button.setObjectName(f"webButton_{repo_id}")
        self.web_button.setIconSize(_LINK_ICON_SIZE)
        set_widget_role(self.web_button, "linkAction")
        self.web_button.setVisible(False)

        for button in (
            self.folder_button,
            self.terminal_button,
            self.github_button,
            self.bitbucket_button,
            self.web_button,
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.setFixedSize(_LINK_BUTTON_WIDTH, _LINK_BUTTON_HEIGHT)

        links.addWidget(self.folder_button)
        links.addWidget(self.terminal_button)
        links.addWidget(self.github_button)
        links.addWidget(self.bitbucket_button)
        links.addWidget(self.web_button)

        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.setContentsMargins(0, 0, 0, 0)
        self.changes_button = QPushButton()
        self.changes_button.setObjectName(f"changesButton_{repo_id}")
        self.changes_button.setToolTip("Show changes")
        set_widget_role(self.changes_button, "changesAction")
        self.pull_button = QPushButton()
        self.pull_button.setObjectName(f"pullButton_{repo_id}")
        self.pull_button.setToolTip("Pull")
        set_widget_role(self.pull_button, "pullAction")
        self.push_button = QPushButton()
        self.push_button.setObjectName(f"pushButton_{repo_id}")
        self.push_button.setToolTip("Push")
        set_widget_role(self.push_button, "pushAction")
        self.check_button = QPushButton("Check")
        self.check_button.setObjectName(f"checkButton_{repo_id}")
        self.check_button.setToolTip("Check for updates")
        set_widget_role(self.check_button, "secondaryAction")
        self.more_button = QPushButton("···")
        self.more_button.setObjectName(f"moreButton_{repo_id}")
        self.more_button.setToolTip("More")
        set_widget_role(self.more_button, "menuAction")

        self._more_menu = QMenu(self.more_button)
        remove_action = self._more_menu.addAction("Remove")
        remove_action.triggered.connect(lambda: self.remove_clicked.emit(self.repo_id))

        for button in (
            self.changes_button,
            self.pull_button,
            self.push_button,
            self.check_button,
            self.more_button,
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.setFixedHeight(26)
        self.more_button.setFixedWidth(22)

        palette = active_palette()
        self._spinners: dict[BusyAction, ButtonBusySpinner] = {
            "pull": ButtonBusySpinner(self.pull_button, color=palette.spinner_pull),
            "push": ButtonBusySpinner(self.push_button, color=palette.spinner_push),
            "check": ButtonBusySpinner(self.check_button, color=palette.spinner_check),
        }
        self.apply_theme()

        buttons.addWidget(self.changes_button)
        buttons.addWidget(self.pull_button)
        buttons.addWidget(self.push_button)
        buttons.addWidget(self.check_button)
        buttons.addWidget(self.more_button)

        main.addWidget(self.drag_handle, alignment=Qt.AlignmentFlag.AlignVCenter)
        main.addWidget(self.name_label, alignment=Qt.AlignmentFlag.AlignVCenter)
        main.addSpacing(2)
        main.addLayout(links)
        main.addStretch(1)
        main.addLayout(buttons)

        self.status_label = QLabel("")
        self.status_label.setObjectName(f"repoStatus_{repo_id}")
        self.status_label.setWordWrap(True)
        set_widget_role(self.status_label, "repoStatus")

        root.addLayout(main)
        root.addWidget(self.status_label)

        self.set_counts(ahead=ahead, behind=behind, changed=changed)
        self.set_origin(origin)
        self.clear_error()

        self.folder_button.clicked.connect(self._open_in_file_manager)
        self.terminal_button.clicked.connect(self._open_in_terminal)
        self.github_button.clicked.connect(self._open_in_browser)
        self.bitbucket_button.clicked.connect(self._open_in_browser)
        self.web_button.clicked.connect(self._open_in_browser)
        self.changes_button.clicked.connect(self._on_changes_button_clicked)
        self.pull_button.clicked.connect(lambda: self.pull_clicked.emit(self.repo_id))
        self.push_button.clicked.connect(lambda: self.push_clicked.emit(self.repo_id))
        self.check_button.clicked.connect(lambda: self.check_clicked.emit(self.repo_id))
        self.more_button.clicked.connect(self._show_more_menu)

    def apply_theme(self) -> None:
        """Recolor theme-dependent icons and spinner rings."""
        palette = active_palette()
        color = palette.link_icon
        self.folder_button.setIcon(svg_icon("folder", color))
        self.terminal_button.setIcon(svg_icon("terminal", color))
        self.github_button.setIcon(svg_icon("github", color))
        self.bitbucket_button.setIcon(svg_icon("bitbucket", color))
        self.web_button.setIcon(svg_icon("external-link", color))
        self._spinners["pull"].set_color(palette.spinner_pull)
        self._spinners["push"].set_color(palette.spinner_push)
        self._spinners["check"].set_color(palette.spinner_check)

    @property
    def repo_path(self) -> str:
        return self._repo_path

    @property
    def origin_url(self) -> str | None:
        return self._origin_url

    @property
    def origin_host(self) -> RemoteHost | None:
        return self._origin_host

    @property
    def ahead_count(self) -> int:
        return self._ahead

    @property
    def behind_count(self) -> int:
        return self._behind

    def set_origin(self, origin: str | None) -> None:
        self._origin_url = origin.strip() if origin else None
        if self._origin_url is None:
            self._origin_browse = None
            self._origin_host = None
        else:
            self._origin_browse = browse_url_for_remote(self._origin_url)
            self._origin_host = remote_host_kind(self._origin_url)

        browse = self._origin_browse
        host = self._origin_host
        self.github_button.setVisible(browse is not None and host == "github")
        self.bitbucket_button.setVisible(browse is not None and host == "bitbucket")
        self.web_button.setVisible(browse is not None and host == "other")

        if browse is None:
            tooltip = self._origin_url or ""
        else:
            tooltip = f"{browse}\nClick to open in browser"
        for button in (self.github_button, self.bitbucket_button, self.web_button):
            button.setToolTip(tooltip)

    def _open_in_file_manager(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._repo_path))

    def _open_in_terminal(self) -> None:
        open_terminal(self._repo_path)

    def _open_in_browser(self) -> None:
        if self._origin_browse is not None:
            QDesktopServices.openUrl(QUrl(self._origin_browse))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        if watched is self.drag_handle:
            return self._handle_drag_events(event)
        return super().eventFilter(watched, event)

    def _handle_drag_events(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.MouseButtonPress:
            mouse_event = event if isinstance(event, QMouseEvent) else None
            if mouse_event is not None and mouse_event.button() == Qt.MouseButton.LeftButton:
                self._drag_start = mouse_event.position().toPoint()
                return True
        elif event.type() == QEvent.Type.MouseMove:
            mouse_event = event if isinstance(event, QMouseEvent) else None
            if (
                mouse_event is not None
                and self._drag_start is not None
                and mouse_event.buttons() & Qt.MouseButton.LeftButton
            ):
                delta = mouse_event.position().toPoint() - self._drag_start
                if delta.manhattanLength() >= QApplication.startDragDistance():
                    self._drag_start = None
                    self._start_drag()
                return True
        elif event.type() == QEvent.Type.MouseButtonRelease:
            self._drag_start = None
            return True
        return False

    def _start_drag(self) -> None:
        mime = QMimeData()
        mime.setData(REPO_ID_MIME, str(self.repo_id).encode("utf-8"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        pixmap = self.grab()
        drag.setPixmap(pixmap)
        drag.setHotSpot(QPoint(16, pixmap.height() // 2))
        drag.exec(Qt.DropAction.MoveAction, Qt.DropAction.MoveAction)

    def set_counts(self, *, ahead: int, behind: int, changed: int) -> None:
        self._ahead = ahead
        self._behind = behind
        self._changed = changed
        self._spinners["pull"].set_idle_text(f"Pull ↓ {behind}")
        self._spinners["push"].set_idle_text(f"Push ↑ {ahead}")
        set_has_commits(self.pull_button, behind > 0)
        set_has_commits(self.push_button, ahead > 0)
        if changed == 0:
            self.changes_button.setText("")
            self.changes_button.setVisible(False)
        elif changed == 1:
            self.changes_button.setText("1 change")
            self.changes_button.setVisible(True)
        else:
            self.changes_button.setText(f"{changed} changes")
            self.changes_button.setVisible(True)

    def _on_changes_button_clicked(self) -> None:
        if self._changed > 0:
            self.changes_clicked.emit(self.repo_id)

    def _show_more_menu(self) -> None:
        self._more_menu.exec(self.more_button.mapToGlobal(self.more_button.rect().bottomLeft()))

    @property
    def is_busy(self) -> bool:
        return self._busy_action is not None

    def set_busy(self, busy: bool, action: BusyAction | None = None) -> None:
        if busy:
            target = action or "check"
            if self._busy_action is not None and self._busy_action != target:
                self._spinners[self._busy_action].stop()
            self._busy_action = target
            self._spinners[target].start()
        else:
            if self._busy_action is not None:
                self._spinners[self._busy_action].stop()
            self._busy_action = None

        active = self._busy_action
        self.pull_button.setEnabled(not busy or active == "pull")
        self.push_button.setEnabled(not busy or active == "push")
        self.check_button.setEnabled(not busy or active == "check")
        self.more_button.setEnabled(not busy)

    def set_error(self, message: str) -> None:
        self.status_label.setText(message)
        self.status_label.setVisible(bool(message))

    def clear_error(self) -> None:
        self.status_label.clear()
        self.status_label.setVisible(False)
