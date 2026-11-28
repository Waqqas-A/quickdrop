# QuickDrop

A small floating shelf for files on KDE Plasma. Drop files in, keep them there while you work, then drag them out into other apps, open them, or copy their paths.

The shelf only holds **references** to your files. QuickDrop never copies, moves, or changes them.

![The QuickDrop shelf](docs/screenshots/shelf.png)

## Features

- Drag files and folders onto the shelf, or paste them with Ctrl+V
- Drag items out into Dolphin, email, chat and upload forms (always as a copy)
- Open files, copy their paths, or show them in Dolphin
- Pin items so they survive "Clear shelf"
- Undo and redo for every removal
- Filter a long shelf by name or path
- Files that were moved or deleted are greyed out automatically
- The shelf is saved between sessions
- System tray icon, optional "always on top"
- `quickdrop file1 file2` adds files to the running shelf
- "Add to QuickDrop" entry in Dolphin's right-click menu

## Install

### From source (recommended for now)

You need Python 3.10 or newer and [pipx](https://pipx.pypa.io).

```bash
git clone https://github.com/YOUR-USERNAME/quickdrop.git
cd quickdrop
pipx install .
bash packaging/install-local.sh
```

The second command adds the application menu entry, the icon and the Dolphin menu entry.

On X11 sessions you may also need the Qt cursor library. On Debian and Ubuntu:

```bash
sudo apt install libxcb-cursor0
```

To update, run `git pull` and then `pipx install --force .` again.
To remove QuickDrop, run `bash packaging/uninstall-local.sh` and `pipx uninstall quickdrop`.

### AppImage

Releases will include a single-file AppImage. Download it from the
[Releases page](https://github.com/YOUR-USERNAME/quickdrop/releases), make it executable and run it:

```bash
chmod +x QuickDrop-*.AppImage
./QuickDrop-*.AppImage
```

## Keyboard shortcuts

| Shortcut | Action |
|---|---|
| Enter / double-click | Open the selected items |
| Ctrl+C | Copy the paths of the selected items |
| Ctrl+Shift+O | Show the selected item in the file manager |
| Ctrl+P | Pin or unpin the selected items |
| Delete | Remove the selected items from the shelf |
| Ctrl+L | Clear the shelf (pinned items stay) |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo |
| Ctrl+V | Add files copied in a file manager |
| Ctrl+O | Choose files to add |
| Ctrl+F | Filter the shelf (Esc clears it) |
| Ctrl+T | Always on top |
| Ctrl+, | Settings |
| F1 | About |
| Ctrl+Q | Quit |

## Notes for Wayland users

On Wayland, applications cannot choose or remember their own window position. To make KDE remember it for QuickDrop, right-click the title bar, choose *More Actions → Configure Special Window Settings…*, add the property **Position** and set it to *Remember*.

"Always on top" works on both Wayland and X11 by asking KWin directly.

## Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

python -m pytest
ruff check src tests
ruff format --check src tests
pyright
```

## License

QuickDrop is free software, licensed under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE).