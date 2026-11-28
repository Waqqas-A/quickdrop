from pathlib import Path

from PySide6.QtGui import QGuiApplication

from quickdrop import actions


def test_copy_paths_puts_one_path_per_line_on_the_clipboard():
    actions.copy_paths_to_clipboard([Path("/a/one.txt"), Path("/b/two.txt")])
    assert QGuiApplication.clipboard().text() == "/a/one.txt\n/b/two.txt"
