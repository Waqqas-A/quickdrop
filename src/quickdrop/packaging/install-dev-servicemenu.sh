#!/usr/bin/env bash
# Installs the "Add to QuickDrop" Dolphin entry for development.
# Run it with the virtual environment active.
set -e

BIN="$(command -v quickdrop)" || {
    echo "Can't find 'quickdrop'. Activate the virtual environment first."
    exit 1
}

DIR="$HOME/.local/share/kio/servicemenus"
mkdir -p "$DIR"

cat > "$DIR/quickdrop-add.desktop" <<EOF
[Desktop Entry]
Type=Service
MimeType=all/all;inode/directory;
Actions=AddToQuickDrop
X-KDE-StartupNotify=false

[Desktop Action AddToQuickDrop]
Name=Add to QuickDrop
Icon=folder-download
Exec="$BIN" %F
EOF

# Recent KDE versions only trust service menus that are marked executable.
chmod +x "$DIR/quickdrop-add.desktop"

echo "Installed: $DIR/quickdrop-add.desktop"
echo "Restart Dolphin (close all its windows) to see the new entry."