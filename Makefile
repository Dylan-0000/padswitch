PREFIX  ?= /usr/local
DESTDIR ?=

PKGDIR   = $(PREFIX)/share/padswitch
ICONDIR  = $(PREFIX)/share/icons/hicolor/scalable/apps

.PHONY: test run install uninstall

test:
	python3 -m unittest discover -s tests -t . -v

run:
	PYTHONPATH=src python3 -m padswitch gui

# The package and the privileged helper are installed root-owned on purpose:
# pkexec must never run a file that an unprivileged user can modify.
install:
	install -d $(DESTDIR)$(PKGDIR) $(DESTDIR)$(PREFIX)/bin $(DESTDIR)$(PREFIX)/libexec \
		$(DESTDIR)$(PREFIX)/share/applications $(DESTDIR)$(ICONDIR)
	rm -rf $(DESTDIR)$(PKGDIR)/padswitch
	cp -r src/padswitch $(DESTDIR)$(PKGDIR)/padswitch
	find $(DESTDIR)$(PKGDIR) -name __pycache__ -type d -prune -exec rm -rf {} +
	find $(DESTDIR)$(PKGDIR) -type d -exec chmod 755 {} + ; find $(DESTDIR)$(PKGDIR) -type f -exec chmod 644 {} +
	sed 's|@PKGDIR@|$(PKGDIR)|' libexec/padswitch-helper > $(DESTDIR)$(PREFIX)/libexec/padswitch-helper
	chmod 755 $(DESTDIR)$(PREFIX)/libexec/padswitch-helper
	printf '#!/bin/sh\nPYTHONPATH="$(PKGDIR)$${PYTHONPATH:+:$$PYTHONPATH}" exec python3 -m padswitch "$$@"\n' \
		> $(DESTDIR)$(PREFIX)/bin/padswitch
	chmod 755 $(DESTDIR)$(PREFIX)/bin/padswitch
	install -m 644 data/padswitch.desktop $(DESTDIR)$(PREFIX)/share/applications/padswitch.desktop
	install -m 644 data/icons/padswitch.svg data/icons/padswitch-off.svg $(DESTDIR)$(ICONDIR)/
	-gtk-update-icon-cache -q -t $(DESTDIR)$(PREFIX)/share/icons/hicolor 2>/dev/null
	-update-desktop-database -q $(DESTDIR)$(PREFIX)/share/applications 2>/dev/null

uninstall:
	rm -rf $(DESTDIR)$(PKGDIR)
	rm -f $(DESTDIR)$(PREFIX)/bin/padswitch $(DESTDIR)$(PREFIX)/libexec/padswitch-helper \
		$(DESTDIR)$(PREFIX)/share/applications/padswitch.desktop \
		$(DESTDIR)$(ICONDIR)/padswitch.svg $(DESTDIR)$(ICONDIR)/padswitch-off.svg
