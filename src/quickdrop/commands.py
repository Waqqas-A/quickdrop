from pathlib import Path

from PySide6.QtGui import QUndoCommand

from quickdrop.shelf_model import ShelfItem, ShelfModel


class RemoveItemsCommand(QUndoCommand):
    """Remove items from the shelf, and know how to put them back."""

    def __init__(self, model: ShelfModel, rows: list[int], text: str) -> None:
        super().__init__(text)  # the text shows up as "Undo <text>" in menus
        self._model = model
        self._paths: list[Path] = []
        for row in rows:
            path = model.path_at(row)
            if path is not None:
                self._paths.append(path)
        self._taken: list[tuple[int, ShelfItem]] = []

    def redo(self) -> None:
        rows = self._model.rows_for_paths(self._paths)
        self._taken = self._model.take_rows(rows)

    def undo(self) -> None:
        self._model.restore(self._taken)
