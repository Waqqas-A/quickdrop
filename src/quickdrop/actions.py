from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PySide6.QtGui import QDesktopServices, QGuiApplication


def open_path(path: Path) -> bool:
    """Open a file or folder with the system's default application."""
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def copy_paths_to_clipboard(paths: list[Path]) -> None:
    """Put the paths on the clipboard as text, one per line."""
    QGuiApplication.clipboard().setText("\n".join(str(p) for p in paths))


def show_in_folder(path: Path) -> bool:
    """Show a file in the file manager, highlighted if the manager supports it."""
    uri = QUrl.fromLocalFile(str(path)).toString()

    # Most Linux file managers implement this standard D-Bus service.
    iface = QDBusInterface(
        "org.freedesktop.FileManager1",
        "/org/freedesktop/FileManager1",
        "org.freedesktop.FileManager1",
        QDBusConnection.sessionBus(),
    )
    if iface.isValid():
        reply = iface.call("ShowItems", [uri], "")
        if reply.type() == QDBusMessage.MessageType.ReplyMessage:
            return True

    # Fallback: just open the folder that contains the file.
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent)))
