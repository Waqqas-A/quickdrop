import os

# Run Qt without a real screen. Must be set before any Qt window is created.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QCoreApplication, QSettings  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_environment(tmp_path, monkeypatch, qapp):
    """Give every test its own empty config and data folders, so tests can never
    read or overwrite your real QuickDrop settings or shelf."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    QSettings.setPath(
        QSettings.Format.NativeFormat,
        QSettings.Scope.UserScope,
        str(tmp_path / "config"),
    )
    QCoreApplication.setOrganizationName("QuickDropTest")
    QCoreApplication.setApplicationName("QuickDropTest")
