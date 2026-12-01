#!/bin/sh
# Build dist/padswitch.noarch.rpm with fpm (https://fpm.readthedocs.io).
# Needs: fpm and rpmbuild (Debian/Ubuntu: apt install rpm ruby; gem install fpm).
set -eu
cd "$(dirname "$0")/.."

VERSION=$(PYTHONPATH=src python3 -c 'import padswitch; print(padswitch.__version__)')
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT
mkdir -p dist

PYTHONPATH=src python3 -m padswitch install --prefix /usr --destdir "$STAGE" >/dev/null
install -d "$STAGE/usr/share/licenses/padswitch"
install -m 644 LICENSE "$STAGE/usr/share/licenses/padswitch/LICENSE"
find "$STAGE" -name __pycache__ -type d -prune -exec rm -rf {} +

rm -f dist/padswitch.noarch.rpm
fpm -s dir -t rpm -n padswitch -v "$VERSION" --iteration 1 \
    --architecture noarch \
    --license MIT \
    --maintainer "Dylan-0000 <198270548+Dylan-0000@users.noreply.github.com>" \
    --url https://github.com/Dylan-0000/padswitch \
    --description "On/off switch for USB game controllers (GTK window, tray icon, CLI)" \
    --depends python3 --depends python3-gobject --depends gtk3 --depends polkit \
    --rpm-summary "On/off switch for USB game controllers" \
    --package dist/padswitch.noarch.rpm \
    -C "$STAGE" usr
echo "built dist/padswitch.noarch.rpm (version $VERSION)"
