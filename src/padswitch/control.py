"""Switching a controller on or off (the unprivileged side)."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Optional

from . import privileged
from .devices import SYSFS, Pad, read_attr


class ControlError(Exception):
    pass


_HELPER_CANDIDATES = (
    "/usr/local/libexec/padswitch-helper",
    "/usr/libexec/padswitch-helper",
    "/usr/lib/padswitch/padswitch-helper",
)


def helper_path() -> Optional[str]:
    """Locate the privileged helper.  ``PADSWITCH_HELPER`` overrides the search
    (useful for development); the source checkout is the last resort."""
    override = os.environ.get("PADSWITCH_HELPER")
    candidates = [override] if override else []
    candidates += list(_HELPER_CANDIDATES)
    # A checkout is a fine place for the helper during development, but not
    # inside an AppImage: its FUSE mount is unreadable for root, so pkexec
    # could never run anything from there.
    if not os.environ.get("APPIMAGE"):
        candidates.append(
            str(Path(__file__).resolve().parents[2] / "libexec" / "padswitch-helper")
        )
    for path in candidates:
        if path and os.access(path, os.X_OK):
            return path
    return None


def is_enabled(pad: Pad, sysfs: Path = SYSFS) -> bool:
    return bool(pad.busid) and read_attr(
        sysfs / "bus" / "usb" / "devices" / pad.busid / "authorized"
    ) == "1"


def set_enabled(pad: Pad, enabled: bool, sysfs: Path = SYSFS, timeout: float = 5.0) -> None:
    """Authorize (``True``) or deauthorize (``False``) the controller's USB device.

    Raises ControlError if it is unplugged, the user dismisses the
    authentication dialog, or the helper refuses.
    """
    if not pad.connected:
        raise ControlError("controller_not_connected")
    value = "1" if enabled else "0"

    if os.geteuid() == 0:
        try:
            privileged.apply(pad.busid, pad.vidpid, value, sysfs)
        except privileged.HelperError as exc:
            raise ControlError(str(exc)) from exc
    else:
        helper = helper_path()
        if helper is None:
            raise ControlError("helper_missing")
        try:
            result = subprocess.run(
                ["pkexec", helper, "set", pad.busid, pad.vidpid, value],
                capture_output=True,
                text=True,
            )
        except FileNotFoundError as exc:
            raise ControlError("pkexec_missing") from exc
        if result.returncode in (126, 127):
            raise ControlError("auth_cancelled")
        if result.returncode != 0:
            raise ControlError(result.stderr.strip() or "helper_failed")

    # The kernel applies the change asynchronously; wait until it is visible.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if is_enabled(pad, sysfs) == enabled:
            return
        time.sleep(0.1)
