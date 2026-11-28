#!/usr/bin/env bash
# Builds dist/QuickDrop-<version>-<arch>.AppImage
# Run it with the virtual environment active (it needs PyInstaller).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="$(grep -oP '__version__ = "\K[^"]+' src/quickdrop/__init__.py)"
ARCH="$(uname -m)"
APPDIR="build/AppDir"
OUT="dist/QuickDrop-${VERSION}-${ARCH}.AppImage"
TOOL="build/tools/appimagetool-${ARCH}.AppImage"
TOOL_URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"

echo "==> Bundling with PyInstaller"
pyinstaller --noconfirm --clean --name quickdrop \
    --paths src \
    --specpath build \
    --add-data "$ROOT/src/quickdrop/resources:quickdrop/resources" \
    packaging/launcher.py

echo "==> Assembling the AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib"
cp -r dist/quickdrop "$APPDIR/usr/lib/quickdrop"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/lib/quickdrop/quickdrop" "$@"
EOF
chmod +x "$APPDIR/AppRun"

cp packaging/quickdrop.desktop "$APPDIR/quickdrop.desktop"
cp src/quickdrop/resources/quickdrop.svg "$APPDIR/quickdrop.svg"
ln -sf quickdrop.svg "$APPDIR/.DirIcon"

if [ ! -x "$TOOL" ]; then
    echo "==> Downloading appimagetool"
    mkdir -p "$(dirname "$TOOL")"
    curl -L --fail -o "$TOOL" "$TOOL_URL"
    chmod +x "$TOOL"
fi

echo "==> Creating the AppImage"
mkdir -p dist
ARCH="$ARCH" "$TOOL" --appimage-extract-and-run "$APPDIR" "$OUT"
chmod +x "$OUT"
echo "Built: $OUT"