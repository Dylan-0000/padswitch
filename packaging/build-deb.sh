#!/bin/sh
# Build dist/padswitch_all.deb (architecture-independent, installs under /usr).
# Needs only dpkg-deb. Run from anywhere: sh packaging/build-deb.sh
set -eu
cd "$(dirname "$0")/.."

VERSION=$(PYTHONPATH=src python3 -c 'import padswitch; print(padswitch.__version__)')
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p dist

PYTHONPATH=src python3 -m padswitch install --prefix /usr --destdir "$STAGE" >/dev/null

# Debian policy: copyright file, no stray bytecode.
install -d "$STAGE/usr/share/doc/padswitch"
install -m 644 LICENSE "$STAGE/usr/share/doc/padswitch/copyright"
find "$STAGE" -name __pycache__ -type d -prune -exec rm -rf {} +

install -d "$STAGE/DEBIAN"
SIZE=$(du -sk "$STAGE" | cut -f1)
cat > "$STAGE/DEBIAN/control" <<EOF
Package: padswitch
Version: $VERSION
Section: utils
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.9), python3-gi, gir1.2-gtk-3.0, pkexec | policykit-1
Recommends: gir1.2-ayatanaappindicator3-0.1
Maintainer: Dylan-0000 <198270548+Dylan-0000@users.noreply.github.com>
Homepage: https://github.com/Dylan-0000/padswitch
Description: On/off switch for USB game controllers
 Hides a USB gamepad or joystick from the whole system, as if it had been
 unplugged, and brings it back on demand. Works with any USB controller, has
 a GTK window and a system-tray icon, and a command line for scripts.
 .
 The switch is applied through a small, root-owned, narrowly validated helper
 run with pkexec.
EOF

# md5sums, as lintian expects.
(cd "$STAGE" && find . -type f ! -path './DEBIAN/*' -printf '%P\0' | xargs -0 md5sum > DEBIAN/md5sums)

dpkg-deb --root-owner-group --build "$STAGE" dist/padswitch_all.deb >/dev/null
echo "built dist/padswitch_all.deb (version $VERSION)"
