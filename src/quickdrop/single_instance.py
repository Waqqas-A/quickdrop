import getpass
import json

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


def _server_name() -> str:
    # One name per user, so two people on the same computer don't collide.
    return f"quickdrop-{getpass.getuser()}"


class InstanceGuard(QObject):
    """Makes sure only one QuickDrop runs, and lets later launches talk to it."""

    # Emitted in the running copy when another launch sends us a list of paths.
    request_received = Signal(list)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._server = QLocalServer(self)
        self._server.newConnection.connect(self._on_new_connection)

    # --- The side that is starting up and wants to hand over its files ---

    def send_to_running(self, paths: list[str]) -> bool:
        """Tell an already-running QuickDrop about these paths.
        Returns False if no other copy is running."""
        socket = QLocalSocket()
        socket.connectToServer(_server_name())
        if not socket.waitForConnected(500):
            return False
        message = json.dumps({"paths": paths}) + "\n"
        socket.write(message.encode("utf-8"))
        socket.flush()
        socket.waitForBytesWritten(1000)
        socket.disconnectFromServer()
        return True

    # --- The side that is running and listens for later launches ---

    def start_server(self) -> bool:
        name = _server_name()
        # A crashed copy can leave a stale socket file behind. We only get here
        # after send_to_running() failed, so nobody is using it and it's safe to clear.
        QLocalServer.removeServer(name)
        if not self._server.listen(name):
            print("Could not start the single-instance server:", self._server.errorString())
            return False
        return True

    def _on_new_connection(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            if socket is None:
                continue
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)

    def _read(self, socket: QLocalSocket) -> None:
        while socket.canReadLine():
            line = bytes(socket.readLine().data()).decode("utf-8", errors="replace")
            try:
                data = json.loads(line)
            except ValueError:
                continue  # ignore garbage
            paths = data.get("paths", []) if isinstance(data, dict) else []
            self.request_received.emit([p for p in paths if isinstance(p, str)])
