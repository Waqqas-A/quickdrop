import os
import tempfile

from PySide6.QtCore import Qt, QTimer
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QWidget

# A small script that KWin runs for us. It finds this program's main window
# (matched by process id) and switches its "keep above others" property.
# windowList() is Plasma 6, clientList() is Plasma 5.
_KEEP_ABOVE_SCRIPT = """
(function () {
    var pid = %d;
    var above = %s;
    var windows = workspace.windowList ? workspace.windowList() : workspace.clientList();
    for (var i = 0; i < windows.length; i++) {
        var w = windows[i];
        if (w.pid === pid && w.normalWindow) {
            w.keepAbove = above;
        }
    }
})();
"""


def _run_kwin_script(source: str) -> bool:
    """Ask KWin to run a script. Returns False if KWin isn't there or refuses."""
    bus = QDBusConnection.sessionBus()
    scripting = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", bus)
    if not scripting.isValid():
        return False

    plugin_name = f"quickdrop-{os.getpid()}"
    with tempfile.NamedTemporaryFile("w", suffix=".js", prefix="quickdrop-", delete=False) as f:
        f.write(source)
        script_path = f.name

    scripting.call("unloadScript", plugin_name)  # clear any leftover copy
    reply = scripting.call("loadScript", script_path, plugin_name)
    arguments = reply.arguments()
    ok = reply.type() == QDBusMessage.MessageType.ReplyMessage and bool(arguments)
    script_id = int(arguments[0]) if ok else -1
    if script_id < 0:
        os.unlink(script_path)
        return False

    script = QDBusInterface(
        "org.kde.KWin",
        f"/Scripting/Script{script_id}",
        "org.kde.kwin.Script",
        bus,
    )
    script.call("run")

    def cleanup() -> None:
        # KWin loads the script file asynchronously, so we wait before cleaning up.
        scripting.call("unloadScript", plugin_name)
        try:
            os.unlink(script_path)
        except OSError:
            pass

    QTimer.singleShot(1500, cleanup)
    return True


def set_always_on_top(window: QWidget, on: bool) -> str:
    """Keep the window above others. Returns "kwin", "flag" or "unsupported"."""
    # 1. KDE (X11 or Wayland): ask the window manager directly.
    script = _KEEP_ABOVE_SCRIPT % (os.getpid(), "true" if on else "false")
    if _run_kwin_script(script):
        return "kwin"

    # 2. Other X11 desktops: the standard Qt window flag works.
    if QGuiApplication.platformName() == "xcb":
        window.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        window.show()  # changing a window flag hides the window, so show it again
        return "flag"

    # 3. Wayland without KWin: nothing an app can do.
    return "unsupported"
