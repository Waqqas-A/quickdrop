from PySide6.QtCore import QByteArray, QSettings

# What happens to the shelf when QuickDrop quits: (label shown, value saved).
ON_QUIT_CHOICES = [
    ("Keep everything on the shelf", "keep"),
    ("Keep only pinned items", "pinned"),
    ("Clear the whole shelf", "clear"),
]


class Settings:
    """Typed access to QuickDrop's saved preferences."""

    def __init__(self) -> None:
        # Uses the organization and app name set in app.py.
        # On Linux the file is ~/.config/QuickDrop/QuickDrop.conf
        self._settings = QSettings()

    def always_on_top(self) -> bool:
        return bool(self._settings.value("window/always_on_top", False, type=bool))

    def set_always_on_top(self, on: bool) -> None:
        self._settings.setValue("window/always_on_top", on)

    def window_geometry(self) -> QByteArray | None:
        value = self._settings.value("window/geometry")
        if isinstance(value, QByteArray):
            return value
        if isinstance(value, (bytes, bytearray)):
            return QByteArray(value)
        return None

    def set_window_geometry(self, geometry: QByteArray) -> None:
        self._settings.setValue("window/geometry", geometry)

    def close_to_tray(self) -> bool:
        return bool(self._settings.value("window/close_to_tray", False, type=bool))

    def set_close_to_tray(self, on: bool) -> None:
        self._settings.setValue("window/close_to_tray", on)

    def on_quit_mode(self) -> str:
        value = str(self._settings.value("shelf/on_quit", "keep"))
        valid = [mode for _label, mode in ON_QUIT_CHOICES]
        return value if value in valid else "keep"

    def set_on_quit_mode(self, mode: str) -> None:
        self._settings.setValue("shelf/on_quit", mode)
