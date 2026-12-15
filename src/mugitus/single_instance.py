"""Single-instance guard using a Qt local server (named pipe on Windows).

A second launch connects to the running instance, asks it to raise its
window, and exits instead of opening a new window.

Ownership is decided by ``QSharedMemory.create()`` (QtCore), which is
exclusive even cross-process. ``QLocalServer``/``QLocalSocket`` (QtNetwork
— *not* QtCore) only carry the activation poke: on Windows another
process may also ``listen()`` successfully, because multiple named-pipe
instances are allowed, so the server name alone cannot prove uniqueness.
The shared-memory claim and the server start happen in ``__init__``,
before any window exists, so a launch racing this one's startup still
sees a running instance instead of opening a second window.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QSharedMemory, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication

APP_SERVER_NAME = "mugitus.single.instance"
ACTIVATE_MESSAGE = b"activate"
_CONNECT_TIMEOUT_MS = 1000


class SingleInstanceGuard:
    def __init__(self, app: QApplication, server_name: str = APP_SERVER_NAME) -> None:
        self._app = app
        self._server_name = server_name
        self._shared = QSharedMemory(f"{server_name}-shared-memory", app)
        self._server: QLocalServer | None = None
        self._on_activate: Callable[[], None] | None = None
        self._activation_pending = False
        self._claimed = self._claim_or_notify()

    def _claim_or_notify(self) -> bool:
        if self._shared.create(1):
            self._start_server()
            return True
        # Segment exists: a running instance owns it, or a crashed one
        # (mainly a stale SysV segment on Unix) left it behind. A live
        # owner holds an attachment, so the attach/detach + re-create
        # below only takes over when the segment really is stale.
        self._shared.attach()
        self._shared.detach()
        if self._shared.create(1):
            self._start_server()
            return True
        return False

    def is_running_elsewhere(self) -> bool:
        """Return True if another instance already owns the server name."""
        if self._claimed:
            return False
        self._notify_existing()
        return True

    def listen(self, on_activate: Callable[[], None]) -> bool:
        """Register the activation callback (server already listens).

        Returns False if this instance does not own the server name.
        """
        self._on_activate = on_activate
        if self._activation_pending:
            self._activation_pending = False
            QTimer.singleShot(0, self._on_activate)
        return self._claimed

    def _start_server(self) -> None:
        # No live owner claimed the name, so anything at it is stale.
        QLocalServer.removeServer(self._server_name)
        server = QLocalServer(self._app)
        if not server.listen(self._server_name):
            return
        self._server = server
        server.newConnection.connect(self._on_new_connection)

    def _notify_existing(self) -> bool:
        socket = QLocalSocket()
        socket.connectToServer(self._server_name)
        if not socket.waitForConnected(_CONNECT_TIMEOUT_MS):
            socket.disconnectFromServer()
            socket.deleteLater()
            return False
        socket.write(ACTIVATE_MESSAGE)
        socket.waitForBytesWritten(_CONNECT_TIMEOUT_MS)
        socket.disconnectFromServer()
        socket.deleteLater()
        return True

    def _on_new_connection(self) -> None:
        assert self._server is not None
        socket = self._server.nextPendingConnection()
        if socket is None:
            return
        socket.disconnected.connect(socket.deleteLater)
        # Any connection to this private pipe is an activation poke from
        # a later launch. Activating on the connection itself (rather
        # than on reading the payload) matters: the sender writes and
        # disconnects immediately, so if this instance is momentarily
        # busy and accepts the connection late, the payload is gone.
        self._activate()

    def _activate(self) -> None:
        if self._on_activate is not None:
            QTimer.singleShot(0, self._on_activate)
        else:
            # Owner is still starting up and has no window yet; deliver
            # the poke once listen() registers the callback.
            self._activation_pending = True

    def close(self) -> None:
        if self._server is not None:
            self._server.close()
            self._server = None
            QLocalServer.removeServer(self._server_name)
        if self._shared.isAttached():
            self._shared.detach()
