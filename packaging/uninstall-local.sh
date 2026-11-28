#!/usr/bin/env bash
# Removes what install-local.sh added. Your saved shelf and settings are not touched.
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"

rm -f "$DATA/applications/quickdrop.desktop" \
      "$DATA/kio/servicemenus/quickdrop-add.desktop" \
      "$DATA/icons/hicolor/scalable/apps/quickdrop.svg"

command -v update-desktop-database >/dev/null && update-desktop-database "$DATA/applications" || true
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
echo "QuickDrop's launcher, icon and Dolphin entry were removed."