#!/usr/bin/env bash
# Installs QuickDrop for the current user: the app, the launcher, the icon and
# the Dolphin "Add to QuickDrop" entry. No root access is needed.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

# 1. Python 3.10 or newer
if ! command -v python3 >/dev/null; then
    echo "Python 3 is not installed. Please install Python 3.10 or newer."
    exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "QuickDrop needs Python 3.10 or newer. You have: $(python3 --version)"
    exit 1
fi

# 2. pipx installs Python apps into their own private environment
if ! command -v pipx >/dev/null; then
    echo "pipx is needed to install QuickDrop. Install it with your package manager:"
    echo "  Debian/Ubuntu:  sudo apt install pipx"
    echo "  Fedora:         sudo dnf install pipx"
    echo "  Arch:           sudo pacman -S python-pipx"
    echo "Then run this script again."
    exit 1
fi

# 3. Make sure the freshly installed command can be found by the steps below
export PATH="$HOME/.local/bin:$PATH"

echo "==> Installing QuickDrop and its requirements (this can take a minute)"
pipx install --force .

echo "==> Adding the launcher, icon and Dolphin entry"
bash packaging/install-local.sh

echo
echo "QuickDrop is installed. Start it from the application menu or run: quickdrop"
case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Note: add ~/.local/bin to your PATH to run 'quickdrop' from a terminal." ;;
esac