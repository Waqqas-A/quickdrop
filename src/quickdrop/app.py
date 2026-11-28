import os
import sys

from PySide6.QtCore import QCommandLineParser, QUrl
from PySide6.QtWidgets import QApplication

from quickdrop import __version__
from quickdrop.main_window import MainWindow
from quickdrop.single_instance import InstanceGuard
from quickdrop.tray import app_icon


def _argument_to_path(argument: str) -> str:
    """Turn a command-line argument into a full path.
    Relative paths are resolved here, because the running copy may have a different
    working folder than the terminal this command was typed in."""
    if argument.startswith("file://"):
        return QUrl(argument).toLocalFile()
    return os.path.abspath(argument)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("QuickDrop")
    app.setApplicationVersion(__version__)
    app.setDesktopFileName("quickdrop")
    app.setOrganizationName("QuickDrop")
    app.setWindowIcon(app_icon())

    # Command line: quickdrop [--help] [--version] [files...]
    parser = QCommandLineParser()
    parser.setApplicationDescription("A floating shelf for files.")
    parser.addHelpOption()
    parser.addVersionOption()
    parser.addPositionalArgument("files", "Files or folders to add to the shelf.", "[files...]")
    parser.process(app)
    paths = [_argument_to_path(arg) for arg in parser.positionalArguments()]

    # Single instance: if QuickDrop is already running, hand the files over and exit.
    guard = InstanceGuard()
    if guard.send_to_running(paths):
        return 0
    guard.start_server()

    window = MainWindow()
    guard.request_received.connect(window.handle_external_request)
    window.show()
    window.apply_startup_state()
    if paths:
        window.add_paths_to_shelf(paths)

    return app.exec()
