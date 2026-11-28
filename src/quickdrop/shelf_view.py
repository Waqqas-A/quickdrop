from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import (
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QPainter,
    QPaintEvent,
    QPalette,
)
from PySide6.QtWidgets import QAbstractItemView, QListView

from quickdrop.mime_utils import paths_from_mime
from quickdrop.shelf_delegate import ShelfDelegate


class ShelfView(QListView):
    """The list widget that displays the shelf."""

    # Emitted when files are dropped on the list. Carries a list of paths.
    paths_dropped = Signal(list)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._empty_text = ""  # shown in the middle of the list when it has no rows

        self.setIconSize(QSize(32, 32))
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.setUniformItemSizes(True)

        # Drag and drop: items can be dragged out, and files can be dropped in.
        self.setAcceptDrops(True)
        # self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.viewport().setAcceptDrops(True)
        self.setDragEnabled(True)

        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        self.setItemDelegate(ShelfDelegate(self))
        # Long names are shortened with "…", so a sideways scroll bar is never needed.
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setMouseTracking(True)
        self.viewport().setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def _accept_if_files(self, event: QDragEnterEvent | QDragMoveEvent) -> None:
        """Accept the drag as a *copy* if it carries files, otherwise refuse."""
        if event.source() is self or not event.mimeData().hasUrls():
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        self._accept_if_files(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        self._accept_if_files(event)

    def dropEvent(self, event: QDropEvent) -> None:
        paths = paths_from_mime(event.mimeData())
        if event.source() is self or not paths:
            event.ignore()
            return
        self.paths_dropped.emit(paths)
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def set_empty_text(self, text: str) -> None:
        """The message to show when the list has no rows. An empty string shows none."""
        if text != self._empty_text:
            self._empty_text = text
            self.viewport().update()

    def paintEvent(self, event: QPaintEvent) -> None:
        super().paintEvent(event)  # draw the rows first (there are none when empty)
        model = self.model()
        if self._empty_text and model is not None and model.rowCount() == 0:
            painter = QPainter(self.viewport())
            painter.setPen(self.palette().color(QPalette.ColorRole.PlaceholderText))
            area = self.viewport().rect().adjusted(20, 20, -20, -20)
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area, int(flags), self._empty_text)
            painter.end()
