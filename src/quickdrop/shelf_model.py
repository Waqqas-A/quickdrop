from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractListModel,
    QFileInfo,
    QMimeData,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
    QUrl,
)
from PySide6.QtGui import QGuiApplication, QIcon, QPalette
from PySide6.QtWidgets import QFileIconProvider


@dataclass
class ShelfItem:
    """One entry on the shelf."""

    path: Path
    pinned: bool = False


class ShelfModel(QAbstractListModel):
    """Holds the items on the shelf."""

    # Custom roles so other code can ask the model for extra information.
    PathRole = Qt.ItemDataRole.UserRole + 1
    MissingRole = Qt.ItemDataRole.UserRole + 2
    PinnedRole = Qt.ItemDataRole.UserRole + 3

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._items: list[ShelfItem] = []
        self._missing: set[Path] = set()  # paths whose file no longer exists
        self._icon_provider = QFileIconProvider()

    # --- Methods Qt requires us to implement -------------------------

    def rowCount(
        self,
        parent: QModelIndex | QPersistentModelIndex = QModelIndex(),  # noqa: B008
    ) -> int:

        if parent.isValid():  # a flat list has no child rows
            return 0
        return len(self._items)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        if not index.isValid() or not (0 <= index.row() < len(self._items)):
            return None

        item = self._items[index.row()]
        path = item.path
        missing = path in self._missing

        if role == Qt.ItemDataRole.DisplayRole:
            name = path.name or str(path)
            if item.pinned:
                name += "  (pinned)"
            if missing:
                name += "  (missing)"
            return f"{name}\n{path}"
        if role == Qt.ItemDataRole.DecorationRole:
            if missing:
                fallback = self._icon_provider.icon(QFileIconProvider.IconType.File)
                return QIcon.fromTheme("dialog-warning", fallback)
            return self._icon_provider.icon(QFileInfo(str(path)))
        if role == Qt.ItemDataRole.FontRole and item.pinned:
            font = QGuiApplication.font()
            font.setBold(True)
            return font
        if role == Qt.ItemDataRole.ForegroundRole and missing:
            palette = QGuiApplication.palette()
            return palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
        if role == Qt.ItemDataRole.ToolTipRole:
            if missing:
                return f"{path}\n\nFile not found. It may have been moved or deleted."
            return str(path)
        if role == self.PathRole:
            return str(path)
        if role == self.MissingRole:
            return missing
        if role == self.PinnedRole:
            return item.pinned
        return None

    def flags(self, index: QModelIndex | QPersistentModelIndex) -> Qt.ItemFlag:
        default = super().flags(index)
        if index.isValid():
            path = self.path_at(index.row())
            # Missing files can't be dragged out, since there is nothing to drop.
            if path is not None and path not in self._missing:
                return default | Qt.ItemFlag.ItemIsDragEnabled
        return default

    def supportedDragActions(self) -> Qt.DropAction:
        # Let the target choose: copy (default) or move.
        return Qt.DropAction.CopyAction | Qt.DropAction.MoveAction

    def mimeTypes(self) -> list[str]:
        return ["text/uri-list"]

    def mimeData(self, indexes: Sequence[QModelIndex]) -> QMimeData:
        mime = QMimeData()
        urls = []
        for index in indexes:
            path = self.path_at(index.row())
            if path is not None and path not in self._missing:
                urls.append(QUrl.fromLocalFile(str(path)))
        mime.setUrls(urls)
        return mime

    # --- Adding, reading and removing --------------------------------

    def add_paths(self, paths: list[str]) -> int:
        """Add paths to the shelf, skipping duplicates. Returns how many were added."""
        known = {item.path for item in self._items}
        new: list[ShelfItem] = []
        for p in paths:
            path = Path(p).absolute()
            if path not in known:
                known.add(path)
                new.append(ShelfItem(path))

        if not new:
            return 0

        self._missing.update(item.path for item in new if not item.path.exists())

        first = len(self._items)
        last = first + len(new) - 1
        self.beginInsertRows(QModelIndex(), first, last)
        self._items.extend(new)
        self.endInsertRows()
        return len(new)

    def paths(self) -> list[Path]:
        """A copy of all paths currently on the shelf."""
        return [item.path for item in self._items]

    def path_at(self, row: int) -> Path | None:
        """The path at a given row, or None if the row doesn't exist."""
        if 0 <= row < len(self._items):
            return self._items[row].path
        return None

    def entries(self) -> list[tuple[Path, bool]]:
        """Every item as a (path, pinned) pair, ready to be saved."""
        return [(item.path, item.pinned) for item in self._items]

    def set_entries(self, entries: list[tuple[Path, bool]]) -> None:
        """Replace the whole shelf. Used once at startup to load the saved items."""
        items: list[ShelfItem] = []
        seen: set[Path] = set()
        for path, pinned in entries:
            if path not in seen:  # ignore duplicates in the file
                seen.add(path)
                items.append(ShelfItem(path, pinned))

        self.beginResetModel()
        self._items = items
        self._missing = {item.path for item in items if not item.path.exists()}
        self.endResetModel()

    def take_rows(self, rows: list[int]) -> list[tuple[int, ShelfItem]]:
        """Remove the given rows and return them as (row, item) pairs, top to bottom."""
        taken: list[tuple[int, ShelfItem]] = []
        # Go from the bottom up so removing one row doesn't shift the others.
        for row in sorted(set(rows), reverse=True):
            if 0 <= row < len(self._items):
                self.beginRemoveRows(QModelIndex(), row, row)
                item = self._items.pop(row)
                self._missing.discard(item.path)
                self.endRemoveRows()
                taken.append((row, item))
        taken.reverse()
        return taken

    def restore(self, entries: list[tuple[int, ShelfItem]]) -> int:
        """Put taken items back at their old positions. Returns how many came back."""
        known = {item.path for item in self._items}
        restored = 0
        # Going top to bottom puts each item back where it was.
        for row, item in sorted(entries, key=lambda entry: entry[0]):
            if item.path in known:  # it was added again in the meantime
                continue
            row = min(row, len(self._items))
            if not item.path.exists():
                self._missing.add(item.path)  # before the view hears about the row
            self.beginInsertRows(QModelIndex(), row, row)
            self._items.insert(row, item)
            self.endInsertRows()
            known.add(item.path)
            restored += 1
        return restored

    def rows_for_paths(self, paths: list[Path]) -> list[int]:
        """The current rows of the given paths (used when redoing a removal)."""
        wanted = set(paths)
        return [row for row, item in enumerate(self._items) if item.path in wanted]

    def unpinned_rows(self) -> list[int]:
        """Rows that 'Clear shelf' would remove."""
        return [row for row, item in enumerate(self._items) if not item.pinned]

    def removable_missing_rows(self) -> list[int]:
        """Rows that 'Remove missing items' would remove (pinned ones are kept)."""
        return [
            row
            for row, item in enumerate(self._items)
            if item.path in self._missing and not item.pinned
        ]

    # --- Pinning -----------------------------------------------------

    def is_pinned(self, row: int) -> bool:
        return 0 <= row < len(self._items) and self._items[row].pinned

    def set_pinned(self, rows: list[int], pinned: bool) -> int:
        """Pin or unpin the given rows. Returns how many actually changed."""
        changed = 0
        for row in set(rows):
            if 0 <= row < len(self._items) and self._items[row].pinned != pinned:
                self._items[row].pinned = pinned
                index = self.index(row)
                self.dataChanged.emit(index, index)
                changed += 1
        return changed

    # --- Missing files and statistics --------------------------------

    def refresh_missing(self) -> bool:
        """Re-check the disk. Returns True if any item changed state."""
        now_missing = {item.path for item in self._items if not item.path.exists()}
        if now_missing == self._missing:
            return False

        changed_rows = [
            row
            for row, item in enumerate(self._items)
            if (item.path in now_missing) != (item.path in self._missing)
        ]
        self._missing = now_missing
        for row in changed_rows:
            index = self.index(row)
            self.dataChanged.emit(index, index)
        return True

    def missing_count(self) -> int:
        return len(self._missing)

    def pinned_count(self) -> int:
        return sum(1 for item in self._items if item.pinned)

    def unpinned_count(self) -> int:
        return sum(1 for item in self._items if not item.pinned)

    def removable_missing_count(self) -> int:
        """Missing items that 'Remove missing' would delete (pinned ones are kept)."""
        return sum(1 for item in self._items if item.path in self._missing and not item.pinned)

    def total_size(self) -> int:
        """Total size in bytes of the files that exist (folders count as 0)."""
        total = 0
        for item in self._items:
            if item.path in self._missing:
                continue
            try:
                if item.path.is_file():
                    total += item.path.stat().st_size
            except OSError:
                pass
        return total
