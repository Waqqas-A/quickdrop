#!/usr/bin/env bash
# Installs QuickDrop's launcher, icon and Dolphin menu entry for the current user.
# Run it after QuickDrop itself is installed (or with the virtual environment active).
set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="$(command -v quickdrop)" || {
    echo "Can't find the 'quickdrop' command."
    echo "Install the app first (pipx install .) or activate the virtual environment."
    exit 1
}
echo "Using: $BIN"

DATA="${XDG_DATA_HOME:-$HOME/.local/share}"

# Copy a template, replacing the plain command with the full path to the real one.
install_template() {
    local content
    content="$(<"$1")"
    mkdir -p "$(dirname "$2")"
    printf '%s\n' "${content//Exec=quickdrop %F/Exec=\"$BIN\" %F}" > "$2"
    chmod 755 "$2"
    echo "Installed $2"
}

install_template "$ROOT/packaging/quickdrop.desktop" "$DATA/applications/quickdrop.desktop"
install_template "$ROOT/packaging/dolphin/quickdrop-add.desktop" "$DATA/kio/servicemenus/quickdrop-add.desktop"

mkdir -p "$DATA/icons/hicolor/scalable/apps"
cp "$ROOT/src/quickdrop/resources/quickdrop.svg" "$DATA/icons/hicolor/scalable/apps/quickdrop.svg"
echo "Installed the icon"

# Ask KDE to refresh its menu cache (harmless if a tool isn't there).
command -v update-desktop-database >/dev/null && update-desktop-database "$DATA/applications" || true
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true

echo "Done. Quit QuickDrop if it is running, then start it from the application menu."