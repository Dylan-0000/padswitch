"""GTK 3 window plus a system-tray icon.

Closing the window hides it and the program keeps running in the tray (when an
AppIndicator implementation is available), so the switch is always one click
away: the tray menu has one check item per controller.  Without tray support,
closing the window quits, as usual.
"""

from __future__ import annotations

import importlib
import sys
import threading
from pathlib import Path
from typing import Dict, List, Optional

from . import config
from .control import ControlError, is_enabled, set_enabled
from .devices import Pad, find_pads
from .i18n import t

APP_ID = "io.github.padswitch"
REFRESH_SECONDS = 2


def _load_gtk():
    try:
        import gi

        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError):
        print("padswitch: " + t("gtk_missing"), file=sys.stderr)
        return None
    return Gtk, GLib


def _load_indicator():
    """Return the AppIndicator module, or None when there is no tray support."""
    try:
        import gi
    except ImportError:
        return None
    for ns in ("AyatanaAppIndicator3", "AppIndicator3"):
        try:
            gi.require_version(ns, "0.1")
            return importlib.import_module(f"gi.repository.{ns}")
        except (ValueError, ImportError):
            continue
    return None


def _checkout_icon_dir() -> Optional[str]:
    """Icons shipped in the source tree, used when running without installing."""
    path = Path(__file__).resolve().parents[2] / "data" / "icons"
    return str(path) if path.is_dir() else None


def run(background: bool = False) -> int:
    loaded = _load_gtk()
    if loaded is None:
        return 1
    Gtk, GLib = loaded
    indicator_mod = _load_indicator()

    class App(Gtk.Application):
        def __init__(self):
            super().__init__(application_id=APP_ID)
            self.start_hidden = background
            self.win = None
            self.pads: List[Pad] = []
            self.busy = set()
            self.rows: Dict[str, dict] = {}
            self.menu_items: Dict[str, dict] = {}
            self.layout: tuple = ()
            self.indicator = None
            self.menu = None

        # ---- lifecycle ---------------------------------------------------
        def do_activate(self):
            first = self.win is None
            if first:
                self.build_window()
                self.build_tray()
                GLib.timeout_add_seconds(REFRESH_SECONDS, self.refresh)
                self.refresh()
            if first and self.start_hidden and self.indicator is not None:
                return  # stay in the tray
            self.win.show_all()
            self.win.present()

        def build_window(self):
            win = Gtk.ApplicationWindow(application=self, title=t("app_title"))
            win.set_default_size(420, 260)
            win.set_icon_name("padswitch")
            win.connect("delete-event", self.on_close)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
            box.set_border_width(16)
            win.add(box)

            self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            self.listbox.get_style_context().add_class("frame")
            scroller = Gtk.ScrolledWindow(hexpand=True, vexpand=True)
            scroller.set_shadow_type(Gtk.ShadowType.NONE)
            scroller.add(self.listbox)
            box.pack_start(scroller, True, True, 0)

            self.empty = Gtk.Label()
            self.empty.set_markup(
                f"<b>{GLib.markup_escape_text(t('no_pads'))}</b>\n"
                f"<small>{GLib.markup_escape_text(t('no_pads_hint'))}</small>"
            )
            self.empty.set_justify(Gtk.Justification.CENTER)
            self.empty.set_line_wrap(True)
            box.pack_start(self.empty, True, True, 0)

            self.error = Gtk.Label(xalign=0)
            self.error.set_line_wrap(True)
            box.pack_start(self.error, False, False, 0)
            self.win = win

        def build_tray(self):
            if indicator_mod is None:
                return
            ind = indicator_mod.Indicator.new_with_path(
                APP_ID,
                "padswitch",
                indicator_mod.IndicatorCategory.HARDWARE,
                _checkout_icon_dir() or "",
            )
            ind.set_title(t("app_title"))
            ind.set_status(indicator_mod.IndicatorStatus.ACTIVE)
            self.indicator = ind
            self.hold()  # keep the process alive while the window is hidden
            self.rebuild_menu()

        def on_close(self, _win, _event):
            if self.indicator is not None:
                self.win.hide()
                return True  # keep running in the tray
            return False

        def quit_app(self, *_):
            if self.indicator is not None:
                self.indicator.set_status(indicator_mod.IndicatorStatus.PASSIVE)
                self.release()
            self.quit()

        def show_window(self, *_):
            self.win.show_all()
            self.win.present()

        # ---- data --------------------------------------------------------
        def refresh(self):
            known = config.load_known()
            self.pads = find_pads(known=known)
            config.remember(self.pads)
            layout = tuple(p.ident for p in self.pads)
            if layout != self.layout:
                self.layout = layout
                self.rebuild_rows()
                self.rebuild_menu()
            self.update_widgets()
            return True

        def toggle(self, pad: Pad, want: bool):
            if pad.ident in self.busy or want == is_enabled(pad):
                return
            self.busy.add(pad.ident)
            self.error.set_text("")
            self.update_widgets()

            def work():
                try:
                    set_enabled(pad, want)
                    err = None
                except ControlError as exc:
                    err = t(str(exc))
                GLib.idle_add(self.toggled_done, pad.ident, err)

            threading.Thread(target=work, daemon=True).start()

        def toggled_done(self, ident: str, err: Optional[str]):
            self.busy.discard(ident)
            if err:
                self.error.set_markup(
                    f"<span foreground='#c0392b'>{GLib.markup_escape_text(err)}</span>"
                )
                self.show_window()
            self.refresh()
            return False

        # ---- window rows ---------------------------------------------------
        def rebuild_rows(self):
            for child in self.listbox.get_children():
                self.listbox.remove(child)
            self.rows = {}
            for pad in self.pads:
                row = Gtk.ListBoxRow(activatable=False, selectable=False)
                hbox = Gtk.Box(spacing=12)
                hbox.set_border_width(10)
                text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                name = Gtk.Label(xalign=0)
                state = Gtk.Label(xalign=0)
                text.pack_start(name, False, False, 0)
                text.pack_start(state, False, False, 0)
                switch = Gtk.Switch(valign=Gtk.Align.CENTER)
                hid = switch.connect(
                    "notify::active",
                    lambda sw, _p, ident=pad.ident: self.on_switch(ident, sw.get_active()),
                )
                hbox.pack_start(text, True, True, 0)
                hbox.pack_end(switch, False, False, 0)
                row.add(hbox)
                self.listbox.add(row)
                self.rows[pad.ident] = dict(name=name, state=state, switch=switch, hid=hid)
            self.listbox.show_all()

        def on_switch(self, ident: str, want: bool):
            pad = next((p for p in self.pads if p.ident == ident), None)
            if pad is not None:
                self.toggle(pad, want)

        # ---- tray menu -----------------------------------------------------
        def rebuild_menu(self):
            if self.indicator is None:
                return
            menu = Gtk.Menu()
            self.menu_items = {}
            for pad in self.pads:
                item = Gtk.CheckMenuItem(label=pad.name)
                hid = item.connect(
                    "toggled",
                    lambda it, ident=pad.ident: self.on_switch(ident, it.get_active()),
                )
                menu.append(item)
                self.menu_items[pad.ident] = dict(item=item, hid=hid)
            if self.pads:
                menu.append(Gtk.SeparatorMenuItem())
            show = Gtk.MenuItem(label=t("show_window"))
            show.connect("activate", self.show_window)
            menu.append(show)
            quit_item = Gtk.MenuItem(label=t("quit"))
            quit_item.connect("activate", self.quit_app)
            menu.append(quit_item)
            menu.show_all()
            self.menu = menu
            self.indicator.set_menu(menu)

        # ---- paint ---------------------------------------------------------
        def update_widgets(self):
            has = bool(self.pads)
            self.listbox.set_visible(has)
            self.empty.set_visible(not has)
            for pad in self.pads:
                busy = pad.ident in self.busy
                row = self.rows.get(pad.ident)
                if row:
                    row["name"].set_markup(f"<b>{GLib.markup_escape_text(pad.name)}</b>")
                    if busy:
                        row["state"].set_text(t("waiting_auth"))
                    elif not pad.connected:
                        row["state"].set_markup(
                            f"<span foreground='#888'>{t('state_unplugged')}</span>"
                        )
                    elif pad.enabled:
                        row["state"].set_markup(
                            f"<span foreground='#2e9e4f'>{t('state_on')}</span>"
                        )
                    else:
                        row["state"].set_markup(
                            f"<span foreground='#c0392b'>{t('state_off')}</span>"
                        )
                    sw = row["switch"]
                    sw.handler_block(row["hid"])
                    sw.set_active(pad.enabled)
                    sw.handler_unblock(row["hid"])
                    sw.set_sensitive(pad.connected and not busy)
                entry = self.menu_items.get(pad.ident)
                if entry:
                    item = entry["item"]
                    item.handler_block(entry["hid"])
                    item.set_active(pad.enabled)
                    item.handler_unblock(entry["hid"])
                    item.set_sensitive(pad.connected and not busy)
            self.update_tray_icon()

        def update_tray_icon(self):
            if self.indicator is None:
                return
            any_off = any(p.connected and not p.enabled for p in self.pads)
            self.indicator.set_icon_full(
                "padswitch-off" if any_off else "padswitch",
                t("state_off") if any_off else t("state_on"),
            )

    return App().run(None)
