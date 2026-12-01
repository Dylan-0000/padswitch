"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from . import __version__, config
from .control import ControlError, is_enabled, set_enabled
from .devices import Pad, find_pads
from .i18n import t


class SelectError(Exception):
    pass


def current_pads() -> List[Pad]:
    pads = find_pads(known=config.load_known())
    config.remember(pads)
    return pads


def select(pads: List[Pad], selector: Optional[str]) -> Pad:
    """Pick one controller by VID:PID, 1-based number, or part of its name."""
    if not pads:
        raise SelectError(t("cli_no_pads"))
    if selector is None:
        if len(pads) == 1:
            return pads[0]
        raise SelectError(t("cli_which") + "\n" + format_table(pads))

    sel = selector.strip().lower()
    exact = [p for p in pads if sel == p.ident.lower()]
    if len(exact) == 1:
        return exact[0]
    by_vidpid = [p for p in pads if sel == p.vidpid.lower()]
    if len(by_vidpid) == 1:
        return by_vidpid[0]
    if len(by_vidpid) > 1:
        raise SelectError(t("cli_ambiguous", sel=selector) + "\n" + format_table(by_vidpid))
    if sel.isdigit() and 1 <= int(sel) <= len(pads):
        return pads[int(sel) - 1]
    matches = [p for p in pads if sel in p.name.lower()]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SelectError(t("cli_unknown", sel=selector))
    raise SelectError(t("cli_ambiguous", sel=selector) + "\n" + format_table(matches))


def state_word(pad: Pad) -> str:
    if not pad.connected:
        return "unplugged"
    return "on" if pad.enabled else "off"


def format_table(pads: List[Pad]) -> str:
    rows = [("#", "ID", t("col_state"), "NAME")]
    for i, p in enumerate(pads, 1):
        rows.append((str(i), p.ident, state_word(p), p.name))
    widths = [max(len(r[c]) for r in rows) for c in range(4)]
    return "\n".join(
        "  ".join(cell.ljust(widths[c]) for c, cell in enumerate(row)).rstrip()
        for row in rows
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="padswitch",
        description="Switch USB game controllers on and off for the whole system.",
    )
    p.add_argument("--version", action="version", version=f"padswitch {__version__}")
    sub = p.add_subparsers(dest="command")

    gui = sub.add_parser("gui", help="open the graphical switch (default)")
    gui.add_argument(
        "--background",
        action="store_true",
        help="start hidden in the system tray (for autostart)",
    )
    for name, text in (
        ("install", "install padswitch system-wide (needs root; AppImage/checkout)"),
        ("uninstall", "remove a system-wide install made by 'install'"),
    ):
        sp = sub.add_parser(name, help=text)
        sp.add_argument("--prefix", default="/usr/local", help="install prefix (default: /usr/local)")
        sp.add_argument("--destdir", default="", help="stage into this directory (packaging)")
    ls = sub.add_parser("list", help="list USB game controllers")
    ls.add_argument("--json", action="store_true", help="machine-readable output")
    for name, text in (
        ("on", "make the system see the controller"),
        ("off", "hide the controller from the system"),
        ("toggle", "flip the current state"),
        ("status", "print on/off/unplugged (exit code 0 only when on)"),
    ):
        sp = sub.add_parser(name, help=text)
        sp.add_argument("device", nargs="?", help="VID:PID, number from 'list', or name")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    cmd = args.command or "gui"

    if cmd == "gui":
        from .gui import run

        return run(background=getattr(args, "background", False))

    if cmd in ("install", "uninstall"):
        from . import install as installer

        try:
            if cmd == "install":
                installer.install(args.prefix, args.destdir)
            else:
                installer.uninstall(args.prefix, args.destdir)
        except installer.InstallError as exc:
            print(f"padswitch: {t(str(exc))}", file=sys.stderr)
            return 1
        print(t("installed" if cmd == "install" else "uninstalled", prefix=args.prefix))
        return 0

    pads = current_pads()

    if cmd == "list":
        if args.json:
            print(
                json.dumps(
                    [
                        {
                            "id": p.ident,
                            "vidpid": p.vidpid,
                            "name": p.name,
                            "busid": p.busid,
                            "connected": p.connected,
                            "enabled": p.enabled,
                        }
                        for p in pads
                    ],
                    indent=2,
                )
            )
        elif pads:
            print(format_table(pads))
        else:
            print(t("cli_no_pads"), file=sys.stderr)
        return 0 if pads else 1

    try:
        pad = select(pads, args.device)
        if cmd == "status":
            print(state_word(pad))
            return 0 if pad.connected and pad.enabled else 1
        want = (not is_enabled(pad)) if cmd == "toggle" else cmd == "on"
        set_enabled(pad, want)
    except SelectError as exc:
        print(f"padswitch: {exc}", file=sys.stderr)
        return 2
    except ControlError as exc:
        print(f"padswitch: {t(str(exc))}", file=sys.stderr)
        return 1
    print(f"{pad.name}: {t('on') if want else t('off')}")
    return 0
