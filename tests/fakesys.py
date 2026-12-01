"""Build a miniature fake /sys tree for tests (never touches the real one)."""

from __future__ import annotations

import struct
from pathlib import Path
from typing import Optional

WIDTH = struct.calcsize("P") * 8


def mask_with(*bits: int) -> str:
    """Render a capability bitmask the way the kernel does in sysfs."""
    words = [0] * (max(bits) // WIDTH + 1)
    for bit in bits:
        words[bit // WIDTH] |= 1 << (bit % WIDTH)
    return " ".join(f"{w:x}" for w in reversed(words))


GAMEPAD_MASK = mask_with(0x130, 0x131, 0x133)  # BTN_SOUTH, BTN_EAST, BTN_NORTH
JOYSTICK_MASK = mask_with(0x120, 0x121)  # BTN_TRIGGER, BTN_THUMB (older sticks)
KEYBOARD_MASK = mask_with(30, 31, 32)  # KEY_A, KEY_S, KEY_D
MOUSE_MASK = mask_with(0x110, 0x111)  # BTN_LEFT, BTN_RIGHT
# Real mask dumped from a USB keyboard's consumer-control interface.
REAL_KEYBOARD_MASK = (
    "3f00733fff 0 0 483ffff17aff32d bfd4444600000000 1 130ff38b17d000 "
    "677bfad9415fed 19ed68000004400 10000002"
)


class FakeSys:
    def __init__(self, root: Path):
        self.root = Path(root)
        (self.root / "class" / "input").mkdir(parents=True)
        (self.root / "bus" / "usb" / "devices").mkdir(parents=True)
        self.roothub = self.root / "devices" / "pci0000:00" / "usb3"
        self.roothub.mkdir(parents=True)

    def usb(
        self,
        busid: str,
        vid: str,
        pid: str,
        product: str = "",
        cls: str = "00",
        authorized: str = "1",
        parent: Optional[Path] = None,
    ) -> Path:
        dev = (parent or self.roothub) / busid
        dev.mkdir(parents=True)
        for name, value in (
            ("idVendor", vid),
            ("idProduct", pid),
            ("product", product),
            ("bDeviceClass", cls),
            ("authorized", authorized),
        ):
            (dev / name).write_text(value + "\n")
        (self.root / "bus" / "usb" / "devices" / busid).symlink_to(dev)
        return dev

    def input(self, usb_dev: Path, number: int, key_mask: str, name: str = "input") -> Path:
        node = usb_dev / f"{usb_dev.name}:1.0" / "input" / f"input{number}"
        (node / "capabilities").mkdir(parents=True)
        (node / "capabilities" / "key").write_text(key_mask + "\n")
        (node / "name").write_text(name + "\n")
        (self.root / "class" / "input" / f"input{number}").symlink_to(node)
        return node

    def authorized(self, busid: str) -> str:
        return (self.root / "bus" / "usb" / "devices" / busid / "authorized").read_text().strip()
