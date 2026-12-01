#!/bin/sh
# Build dist/padswitch-x86_64.AppImage.
#
# This is a *thin* AppImage: it bundles padswitch itself but uses the host's
# Python 3 and GTK 3 (python3-gi), which every mainstream desktop already has.
# It can run the GUI and CLI by itself, but switching a controller needs the
# root-owned helper, and root cannot read an AppImage's FUSE mount, so the
# helper is installed once with:  sudo ./padswitch-x86_64.AppImage install
#
# Needs appimagetool: set APPIMAGETOOL=/path/to/it, or have it on PATH.
# With --appdir-only, just assemble dist/AppDir (used to test without the tool).
set -eu
cd "$(dirname "$0")/.."

APPDIR=dist/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib/padswitch" dist

# Same layout as the source checkout, so "padswitch install" works from inside.
cp -r src libexec data "$APPDIR/usr/lib/padswitch/"
find "$APPDIR" -name __pycache__ -type d -prune -exec rm -rf {} +

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export PYTHONPATH="$HERE/usr/lib/padswitch/src${PYTHONPATH:+:$PYTHONPATH}"
exec python3 -m padswitch "$@"
EOF
chmod 755 "$APPDIR/AppRun"

cp data/padswitch.desktop "$APPDIR/padswitch.desktop"
cp data/icons/padswitch.svg "$APPDIR/padswitch.svg"
ln -s padswitch.svg "$APPDIR/.DirIcon"

if [ "${1:-}" = "--appdir-only" ]; then
    echo "assembled $APPDIR"
    exit 0
fi

TOOL="${APPIMAGETOOL:-$(command -v appimagetool || true)}"
[ -n "$TOOL" ] || { echo "appimagetool not found (set APPIMAGETOOL)" >&2; exit 1; }
rm -f dist/padswitch-x86_64.AppImage
# No FUSE needed (CI containers don't have it); ignored if the tool isn't an AppImage.
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" dist/padswitch-x86_64.AppImage
echo "built dist/padswitch-x86_64.AppImage"
