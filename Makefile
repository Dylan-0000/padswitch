PREFIX  ?= /usr/local
DESTDIR ?=

.PHONY: test run install uninstall deb rpm appimage

test:
	python3 -m unittest discover -s tests -t . -v

run:
	PYTHONPATH=src python3 -m padswitch gui

# What is installed, and where, is decided in src/padswitch/install.py so that
# make, the .deb/.rpm builders and "padswitch install" can never disagree.
install:
	PYTHONPATH=src python3 -m padswitch install --prefix "$(PREFIX)" --destdir "$(DESTDIR)"

uninstall:
	PYTHONPATH=src python3 -m padswitch uninstall --prefix "$(PREFIX)" --destdir "$(DESTDIR)"

# Release artifacts land in dist/.
deb:
	sh packaging/build-deb.sh

rpm:
	sh packaging/build-rpm.sh

appimage:
	sh packaging/build-appimage.sh
