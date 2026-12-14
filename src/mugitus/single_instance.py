"""Single-instance guard using a Qt local server (named pipe on Windows).

A second launch connects to the running instance, asks it to raise its
window, and exits instead of opening a new window.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QLocalServer, QLocalSocket, QTimer  # type: ignore[attr-defined]
from PySide6.QtWidgets import QApplication

APP_SERVER_NAME = "mugitus.single.instance"
ACTIVATE_MESSAGE = b"activate"


class SingleInstanceGuard:
    def __init__(self, app: QApplication) -> None:
        self._app = app
        self._server: QLocalServer | None = None
        self._on_activate: Callable[[], None] | None = None

    def is_running_elsewhere(self) -> bool:
        """Return True if another instance already owns the server name."""
        socket = QLocalSocket()
        socket.connectToServer(APP_SERVER_NAME)
        if socket.waitForConnected(500):
            socket.write(ACTIVATE_MESSAGE)
            socket.waitForBytesWritten(500)
            socket.disconnectFromServer()
            return True
        return False

    def listen(self, on_activate: Callable[[], None]) -> bool:
        """Start listening for activation requests from later launches.

        Returns False if the server name could not be bound.
        """
        self._on_activate = on_activate
        # A crashed previous process may leave the name behind.
        QLocalServer.removeServer(APP_SERVER_NAME)
        server = QLocalServer()
        if not server.listen(APP_SERVER_NAME):
            return False
        self._server = server
        server.newConnection.connect(self._on_new_connection)
        return True

    def _on_new_connection(self) -> None:
        assert self._server is not None
        socket = self._server.nextPendingConnection()
        if socket is None:
            return
        socket.readyRead.connect(lambda: self._read(socket))
        socket.disconnected.connect(socket.deleteLater)

    def _read(self, socket: QLocalSocket) -> None:
        if socket.readAll() == ACTIVATE_MESSAGE and self._on_activate is not None:
            QTimer.singleShot(0, self._on_activate)

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
