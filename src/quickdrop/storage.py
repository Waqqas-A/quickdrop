import json
import os
from pathlib import Path

from PySide6.QtCore import QStandardPaths

FORMAT_VERSION = 1


def default_shelf_file() -> Path:
    """Where the shelf is saved, e.g. ~/.local/share/QuickDrop/QuickDrop/shelf.json"""
    folder = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(folder) / "shelf.json"


def save_entries(file: Path, entries: list[tuple[Path, bool]]) -> bool:
    """Save (path, pinned) pairs. Returns False if saving failed."""
    data = {
        "version": FORMAT_VERSION,
        "items": [{"path": str(path), "pinned": pinned} for path, pinned in entries],
    }
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file first, then swap it in. If the program dies
        # halfway through writing, the old good file is still intact.
        temp = file.with_suffix(".tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(temp, file)
    except OSError as error:
        print("Could not save the shelf:", error)
        return False
    return True


def load_entries(file: Path) -> list[tuple[Path, bool]]:
    """Load (path, pinned) pairs. A missing or damaged file gives an empty shelf."""
    if not file.exists():
        return []
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print("Could not read the saved shelf:", error)
        return []

    items = data.get("items", []) if isinstance(data, dict) else []
    entries: list[tuple[Path, bool]] = []
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("path"), str):
            entries.append((Path(item["path"]), bool(item.get("pinned", False))))
    return entries
