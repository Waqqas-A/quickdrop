from PySide6.QtCore import QMimeData, QUrl

from quickdrop.mime_utils import paths_from_mime


def test_local_files_become_paths():
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile("/home/me/a.txt"), QUrl.fromLocalFile("/tmp/b b.png")])
    assert paths_from_mime(mime) == ["/home/me/a.txt", "/tmp/b b.png"]


def test_web_links_are_ignored():
    mime = QMimeData()
    mime.setUrls([QUrl("https://example.com/x.png")])
    assert paths_from_mime(mime) == []


def test_plain_text_gives_nothing():
    mime = QMimeData()
    mime.setText("just some text")
    assert paths_from_mime(mime) == []
