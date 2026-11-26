"""Single repository row in the main list."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout

from mugitus.theme import set_has_commits, set_widget_role


class RepoRowWidget(QFrame):
    push_clicked = Signal(int)
    pull_clicked = Signal(int)
    check_clicked = Signal(int)
    remove_clicked = Signal(int)

    def __init__(
        self,
        repo_id: int,
        name: str,
        path: str,
        *,
        ahead: int = 0,
        behind: int = 0,
        changed: int = 0,
        parent: QFrame | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo_id = repo_id
        self.setObjectName(f"repoRow_{repo_id}")
        self.setFrameShape(QFrame.Shape.NoFrame)
        set_widget_role(self, "repoCard")

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 6, 10, 6)
        root.setSpacing(3)

        main = QHBoxLayout()
        main.setSpacing(8)
        main.setContentsMargins(0, 0, 0, 0)

        info = QVBoxLayout()
        info.setSpacing(1)
        info.setContentsMargins(0, 0, 0, 0)

        self.name_label = QLabel(name)
        self.name_label.setObjectName(f"repoName_{repo_id}")
        set_widget_role(self.name_label, "repoName")

        self.path_label = QLabel(path)
        self.path_label.setObjectName(f"repoPath_{repo_id}")
        self.path_label.setWordWrap(False)
        self.path_label.setToolTip(path)
        self.path_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        set_widget_role(self.path_label, "repoPath")

        meta = QHBoxLayout()
        meta.setSpacing(8)
        meta.setContentsMargins(0, 0, 0, 0)

        self.changes_label = QLabel("")
        self.changes_label.setObjectName(f"repoChanges_{repo_id}")
        set_widget_role(self.changes_label, "repoChanges")

        meta.addWidget(self.path_label, stretch=1)
        meta.addWidget(self.changes_label)

        info.addWidget(self.name_label)
        info.addLayout(meta)

        buttons = QHBoxLayout()
        buttons.setSpacing(4)
        buttons.setContentsMargins(0, 0, 0, 0)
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
        self.remove_button = QPushButton("Remove")
        self.remove_button.setObjectName(f"removeButton_{repo_id}")
        set_widget_role(self.remove_button, "ghostDanger")

        for button in (
            self.pull_button,
            self.push_button,
            self.check_button,
            self.remove_button,
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
            button.setFixedHeight(26)

        buttons.addWidget(self.pull_button)
        buttons.addWidget(self.push_button)
        buttons.addWidget(self.check_button)
        buttons.addWidget(self.remove_button)

        main.addLayout(info, stretch=1)
        main.addLayout(buttons)

        self.status_label = QLabel("")
        self.status_label.setObjectName(f"repoStatus_{repo_id}")
        self.status_label.setWordWrap(True)
        set_widget_role(self.status_label, "repoStatus")

        root.addLayout(main)
        root.addWidget(self.status_label)

        self.set_counts(ahead=ahead, behind=behind, changed=changed)
        self.clear_error()

        self.pull_button.clicked.connect(lambda: self.pull_clicked.emit(self.repo_id))
        self.push_button.clicked.connect(lambda: self.push_clicked.emit(self.repo_id))
        self.check_button.clicked.connect(lambda: self.check_clicked.emit(self.repo_id))
        self.remove_button.clicked.connect(lambda: self.remove_clicked.emit(self.repo_id))

    def set_counts(self, *, ahead: int, behind: int, changed: int) -> None:
        self.pull_button.setText(f"Pull ↓ {behind}")
        self.push_button.setText(f"Push ↑ {ahead}")
        set_has_commits(self.pull_button, behind > 0)
        set_has_commits(self.push_button, ahead > 0)
        if changed == 0:
            self.changes_label.setText("Clean working tree")
        elif changed == 1:
            self.changes_label.setText("1 uncommitted file")
        else:
            self.changes_label.setText(f"{changed} uncommitted files")
        set_has_commits(self.changes_label, changed > 0)

    def set_busy(self, busy: bool) -> None:
        self.pull_button.setEnabled(not busy)
        self.push_button.setEnabled(not busy)
        self.check_button.setEnabled(not busy)
        self.remove_button.setEnabled(not busy)

    def set_error(self, message: str) -> None:
        self.status_label.setText(message)
        self.status_label.setVisible(bool(message))

    def clear_error(self) -> None:
        self.status_label.clear()
        self.status_label.setVisible(False)
