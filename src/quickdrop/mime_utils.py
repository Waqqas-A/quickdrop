from PySide6.QtCore import QMimeData


def paths_from_mime(mime: QMimeData) -> list[str]:
    """Extract local file paths from drag-and-drop or clipboard data."""

    if not mime.hasUrls():
        return []
    return [url.toLocalFile() for url in mime.urls() if url.isLocalFile()]
