#!/usr/bin/env bash
# Removes QuickDrop. Your saved shelf and settings are left alone.
set -uo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

bash packaging/uninstall-local.sh
command -v pipx >/dev/null && pipx uninstall quickdrop || true
echo "QuickDrop was removed."
echo "To also delete its data: rm -r ~/.local/share/QuickDrop ~/.config/QuickDrop"