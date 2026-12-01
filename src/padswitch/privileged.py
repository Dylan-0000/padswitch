"""The only code that runs as root.

It is reached through ``pkexec libexec/padswitch-helper set BUSID VID:PID 0|1``
and deliberately does as little as possible:

* the bus id and VID:PID are validated against strict patterns, so nothing can
  escape ``/sys/bus/usb/devices``;
* the device's real VID:PID must match the one the caller expected, which
  protects against the controller having moved port between two calls;
* USB hubs are never touched;
* **disabling** is only allowed for devices that currently look like game
  controllers, so this cannot be used to switch off a keyboard or a disk.
  **Enabling** only restores a device and is always allowed.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List

from .devices import BUSID_RE, SYSFS, VIDPID_RE, find_pads, read_attr


class HelperError(Exception):
    pass


def apply(busid: str, vidpid: str, value: str, sysfs: Path = SYSFS) -> None:
    if not BUSID_RE.match(busid):
        raise HelperError("invalid bus id")
    if not VIDPID_RE.match(vidpid):
        raise HelperError("invalid VID:PID")
    if value not in ("0", "1"):
        raise HelperError("value must be 0 or 1")

    dev = sysfs / "bus" / "usb" / "devices" / busid
    if not (dev / "idVendor").is_file():
        raise HelperError(f"no USB device at {busid}")
    actual = f"{read_attr(dev / 'idVendor')}:{read_attr(dev / 'idProduct')}".lower()
    if actual != vidpid:
        raise HelperError(f"device at {busid} is {actual}, expected {vidpid}")
    if read_attr(dev / "bDeviceClass") == "09":
        raise HelperError("refusing to touch a USB hub")
    if value == "0" and not any(p.busid == busid for p in find_pads(sysfs)):
        raise HelperError(f"{busid} is not a game controller; refusing to disable it")

    try:
        (dev / "authorized").write_text(value)
    except OSError as exc:
        raise HelperError(f"cannot write 'authorized': {exc}") from exc


def main(argv: List[str]) -> int:
    if len(argv) != 4 or argv[0] != "set":
        print("usage: padswitch-helper set BUSID VID:PID 0|1", file=sys.stderr)
        return 2
    try:
        apply(argv[1], argv[2], argv[3])
    except HelperError as exc:
        print(f"padswitch-helper: {exc}", file=sys.stderr)
        return 1
    return 0
