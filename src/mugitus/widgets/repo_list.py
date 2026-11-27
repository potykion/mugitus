"""Scrollable repository list with drag-and-drop reorder."""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import QVBoxLayout, QWidget

from mugitus.widgets.repo_row import REPO_ID_MIME, RepoRowWidget


class RepoListContainer(QWidget):
    order_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("listContainer")
        self.setAcceptDrops(True)
        self._layout = QVBoxLayout(self)
        self._layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(6)

    @property
    def rows_layout(self) -> QVBoxLayout:
        return self._layout

    def clear_rows(self) -> None:
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item is None:
                break
            widget = item.widget()
            if widget is not None:
                widget.removeEventFilter(self)
                widget.deleteLater()

    def add_row(self, row: RepoRowWidget) -> None:
        row.setAcceptDrops(True)
        row.installEventFilter(self)
        self._layout.addWidget(row)

    def remove_row(self, row: RepoRowWidget) -> None:
        row.removeEventFilter(self)
        self._layout.removeWidget(row)

    def ordered_ids(self) -> list[int]:
        ids: list[int] = []
        for index in range(self._layout.count()):
            item = self._layout.itemAt(index)
            if item is None:
                continue
            widget = item.widget()
            if isinstance(widget, RepoRowWidget):
                ids.append(widget.repo_id)
        return ids

    def apply_order(self, ordered_ids: list[int]) -> None:
        rows: dict[int, RepoRowWidget] = {}
        for index in range(self._layout.count()):
            item = self._layout.itemAt(index)
            if item is None:
                continue
            widget = item.widget()
            if isinstance(widget, RepoRowWidget):
                rows[widget.repo_id] = widget
        while self._layout.count():
            self._layout.takeAt(0)
        for repo_id in ordered_ids:
            row = rows.pop(repo_id, None)
            if row is not None:
                self._layout.addWidget(row)
        for row in rows.values():
            self._layout.addWidget(row)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        if isinstance(watched, RepoRowWidget):
            if event.type() == QEvent.Type.DragEnter and isinstance(event, QDragEnterEvent):
                return self._accept_repo_drag(event)
            if event.type() == QEvent.Type.DragMove and isinstance(event, QDragMoveEvent):
                return self._accept_repo_drag(event)
            if event.type() == QEvent.Type.Drop and isinstance(event, QDropEvent):
                return self._handle_row_drop(watched, event)
        return super().eventFilter(watched, event)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        self._accept_repo_drag(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:  # noqa: N802
        self._accept_repo_drag(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        repo_id = self._repo_id_from_mime(event)
        if repo_id is None:
            event.ignore()
            return
        insert_at = self._drop_index(event.position().toPoint())
        if self._move_repo(repo_id, insert_at):
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.accept()

    def _accept_repo_drag(self, event: QDragEnterEvent | QDragMoveEvent) -> bool:
        if event.mimeData().hasFormat(REPO_ID_MIME):
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
            return True
        event.ignore()
        return True

    def _handle_row_drop(self, target: RepoRowWidget, event: QDropEvent) -> bool:
        repo_id = self._repo_id_from_mime(event)
        if repo_id is None:
            event.ignore()
            return True

        target_index = self._index_of(target.repo_id)
        if target_index < 0:
            event.ignore()
            return True

        insert_at = target_index
        if event.position().y() > target.height() / 2:
            insert_at += 1

        if self._move_repo(repo_id, insert_at):
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
        else:
            event.accept()
        return True

    def _move_repo(self, repo_id: int, insert_at: int) -> bool:
        current = self._index_of(repo_id)
        if current < 0:
            return False

        if current < insert_at:
            insert_at -= 1
        if insert_at == current:
            return False

        item = self._layout.takeAt(current)
        if item is None:
            return False
        widget = item.widget()
        if widget is None:
            return False
        self._layout.insertWidget(insert_at, widget)
        self.order_changed.emit(self.ordered_ids())
        return True

    def _repo_id_from_mime(self, event: QDropEvent) -> int | None:
        payload = bytes(event.mimeData().data(REPO_ID_MIME).data())
        if not payload:
            return None
        try:
            return int(payload.decode("utf-8"))
        except ValueError:
            return None

    def _index_of(self, repo_id: int) -> int:
        for index in range(self._layout.count()):
            item = self._layout.itemAt(index)
            if item is None:
                continue
            widget = item.widget()
            if isinstance(widget, RepoRowWidget) and widget.repo_id == repo_id:
                return index
        return -1

    def _drop_index(self, pos: QPoint) -> int:
        y = pos.y()
        for index in range(self._layout.count()):
            item = self._layout.itemAt(index)
            if item is None:
                continue
            widget = item.widget()
            if widget is None:
                continue
            if y < widget.geometry().center().y():
                return index
        return self._layout.count()
