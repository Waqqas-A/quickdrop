from collections.abc import Sequence
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

ICON_FILE = Path(__file__).parent / "resources" / "quickdrop.svg"


def app_icon() -> QIcon:
    """QuickDrop's own icon, or a theme icon if the file can't be loaded."""
    if ICON_FILE.exists():
        icon = QIcon(str(ICON_FILE))
        if not icon.isNull():
            return icon
    return QIcon.fromTheme("folder-download", QIcon.fromTheme("folder"))


class TrayIcon(QSystemTrayIcon):
    """The tray icon and its menu."""

    # Emitted when the user wants the window shown or hidden.
    toggle_requested = Signal()

    def __init__(
        self,
        menu_actions: Sequence[QAction],
        quit_action: QAction,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(app_icon(), parent)
        self.setToolTip("QuickDrop")

        self.toggle_action = QAction("Hide shelf", self)
        self.toggle_action.triggered.connect(lambda: self.toggle_requested.emit())

        # We keep the menu on self: the tray icon does not take ownership of it.
        self._menu = QMenu()
        self._menu.addAction(self.toggle_action)
        self._menu.addSeparator()
        for action in menu_actions:
            self._menu.addAction(action)
        self._menu.addSeparator()
        self._menu.addAction(quit_action)
        self.setContextMenu(self._menu)

        self.activated.connect(self._on_activated)

    def set_window_visible(self, visible: bool) -> None:
        """Keep the first menu entry's text in step with the window."""
        self.toggle_action.setText("Hide shelf" if visible else "Show shelf")

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        # A plain left click. Right-click opens the menu by itself.
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_requested.emit()
