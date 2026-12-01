"""Discovery of USB game controllers through sysfs.

Everything here is read-only and takes the sysfs root as a parameter so it can
be tested against a fake tree.

How a controller is found
-------------------------
Every input device the kernel creates lives under ``/sys/class/input/inputN``.
A device is treated as a gamepad when its ``capabilities/key`` bitmask contains
any button in the ``BTN_JOYSTICK``/``BTN_GAMEPAD`` range (0x120-0x13f), which is
what the kernel and SDL use to tell controllers from keyboards and mice.  We
then walk up the sysfs tree to the owning USB device, whose ``authorized``
attribute is what the switch flips.

A controller that has been switched off disappears from ``/sys/class/input``
(its USB device stays in ``/sys/bus/usb/devices``), so previously seen
controllers are remembered by ``VID:PID`` and matched against the USB bus.
"""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

SYSFS = Path("/sys")

# "\Z", not "$": in Python "$" also matches before a trailing newline.
BUSID_RE = re.compile(r"\d+-\d+(\.\d+)*\Z")
VIDPID_RE = re.compile(r"[0-9a-f]{4}:[0-9a-f]{4}\Z")

BTN_JOYSTICK = 0x120  # first button of the joystick range
BTN_GAMEPAD = 0x130  # first button of the gamepad range
_USB_CLASS_HUB = "09"


@dataclass
class Pad:
    """A USB game controller as the system currently sees it."""

    vidpid: str  # "054c:0268"
    name: str
    busid: Optional[str]  # "3-2"; None when the controller is not plugged in
    enabled: bool  # USB device is authorized
    ident: str = ""  # unique handle shown to the user (see find_pads)

    @property
    def connected(self) -> bool:
        return self.busid is not None


def read_attr(path: Path) -> str:
    try:
        return path.read_text(errors="replace").strip()
    except OSError:
        return ""


def key_bit(mask: str, bit: int) -> bool:
    """Test one bit of a sysfs capability bitmask (space-separated hex words,
    most significant word first, one word per ``unsigned long``)."""
    words = mask.split()
    width = struct.calcsize("P") * 8
    index, offset = divmod(bit, width)
    if index >= len(words):
        return False
    try:
        return bool((int(words[-1 - index], 16) >> offset) & 1)
    except ValueError:
        return False


def is_gamepad_mask(mask: str) -> bool:
    return any(key_bit(mask, b) for b in range(BTN_JOYSTICK, BTN_GAMEPAD + 0x10))


def usb_device_of(node: Path) -> Optional[Path]:
    """Return the sysfs directory of the USB device that owns *node*.

    The closest ancestor that has an ``idVendor`` file is the device itself
    (interface directories do not have one), so a controller plugged into a hub
    resolves to its own port, never to the hub.
    """
    real = node.resolve()
    for current in (real, *real.parents):
        if (current / "idVendor").is_file():
            return current if BUSID_RE.match(current.name) else None
        if current.name == "devices":
            break
    return None


def _usb_devices(sysfs: Path):
    base = sysfs / "bus" / "usb" / "devices"
    try:
        entries = sorted(base.iterdir())
    except OSError:
        return
    for entry in entries:
        if BUSID_RE.match(entry.name) and (entry / "idVendor").is_file():
            yield entry


def _vidpid(dev: Path) -> str:
    return f"{read_attr(dev / 'idVendor')}:{read_attr(dev / 'idProduct')}".lower()


def _name(dev: Path, vidpid: str, fallback: str = "") -> str:
    return read_attr(dev / "product") or fallback or vidpid


def find_pads(sysfs: Path = SYSFS, known: Optional[Dict[str, str]] = None) -> List[Pad]:
    """List USB game controllers: active ones plus remembered ones.

    *known* maps ``VID:PID`` to a display name for controllers seen before, so
    that a switched-off controller still shows up (as disabled).
    """
    known = known or {}
    found: Dict[str, Pad] = {}  # busid -> Pad

    input_class = sysfs / "class" / "input"
    try:
        nodes = sorted(input_class.glob("input[0-9]*"))
    except OSError:
        nodes = []
    for node in nodes:
        if not is_gamepad_mask(read_attr(node / "capabilities" / "key")):
            continue
        dev = usb_device_of(node)
        if dev is None or read_attr(dev / "bDeviceClass") == _USB_CLASS_HUB:
            continue
        if dev.name in found:
            continue
        vidpid = _vidpid(dev)
        found[dev.name] = Pad(
            vidpid=vidpid,
            name=_name(dev, vidpid, read_attr(node / "name")),
            busid=dev.name,
            enabled=read_attr(dev / "authorized") == "1",
        )

    # Remembered controllers that are not exposing an input device right now
    # (switched off, or still enumerating).
    for dev in _usb_devices(sysfs):
        if dev.name in found or read_attr(dev / "bDeviceClass") == _USB_CLASS_HUB:
            continue
        vidpid = _vidpid(dev)
        if vidpid in known:
            found[dev.name] = Pad(
                vidpid=vidpid,
                name=_name(dev, vidpid, known[vidpid]),
                busid=dev.name,
                enabled=read_attr(dev / "authorized") == "1",
            )

    pads = list(found.values())
    pads.sort(key=lambda p: (p.vidpid, p.busid or ""))

    # Remembered controllers that are not on the bus at all (unplugged).
    present = {p.vidpid for p in pads} | {_vidpid(d) for d in _usb_devices(sysfs)}
    for vidpid, name in sorted(known.items()):
        if vidpid not in present:
            pads.append(Pad(vidpid=vidpid, name=name, busid=None, enabled=False))

    # Two identical controllers share a VID:PID; tell them apart by port.
    counts: Dict[str, int] = {}
    for p in pads:
        counts[p.vidpid] = counts.get(p.vidpid, 0) + 1
    for p in pads:
        if counts[p.vidpid] > 1 and p.busid:
            p.ident = f"{p.vidpid}@{p.busid}"
        else:
            p.ident = p.vidpid
    return pads
