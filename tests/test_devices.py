import os
import tempfile
import unittest
from pathlib import Path

from padswitch import config
from padswitch.devices import find_pads, is_gamepad_mask, key_bit

from .fakesys import (
    GAMEPAD_MASK,
    JOYSTICK_MASK,
    KEYBOARD_MASK,
    MOUSE_MASK,
    REAL_KEYBOARD_MASK,
    FakeSys,
    mask_with,
)


class MaskTests(unittest.TestCase):
    def test_key_bit_roundtrip(self):
        mask = mask_with(0, 63, 64, 304)
        for bit in (0, 63, 64, 304):
            self.assertTrue(key_bit(mask, bit), bit)
        for bit in (1, 62, 65, 303, 305, 1000):
            self.assertFalse(key_bit(mask, bit), bit)

    def test_gamepad_vs_other_devices(self):
        self.assertTrue(is_gamepad_mask(GAMEPAD_MASK))
        self.assertTrue(is_gamepad_mask(JOYSTICK_MASK))
        self.assertFalse(is_gamepad_mask(KEYBOARD_MASK))
        self.assertFalse(is_gamepad_mask(MOUSE_MASK))
        self.assertFalse(is_gamepad_mask(REAL_KEYBOARD_MASK))
        self.assertFalse(is_gamepad_mask(""))
        self.assertFalse(is_gamepad_mask("zz"))


class FindPadsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.sys = FakeSys(Path(self._tmp.name))

    def test_finds_gamepad_and_ignores_keyboard(self):
        pad = self.sys.usb("3-2", "054c", "0268", "PLAYSTATION(R)3 Controller")
        self.sys.input(pad, 33, GAMEPAD_MASK)
        self.sys.input(pad, 34, KEYBOARD_MASK)  # motion-sensor style sibling
        kb = self.sys.usb("1-7", "1a2c", "9209", "USB Gaming Keyboard")
        self.sys.input(kb, 4, KEYBOARD_MASK)

        pads = find_pads(self.sys.root)
        self.assertEqual(len(pads), 1)
        self.assertEqual(pads[0].vidpid, "054c:0268")
        self.assertEqual(pads[0].busid, "3-2")
        self.assertEqual(pads[0].name, "PLAYSTATION(R)3 Controller")
        self.assertTrue(pads[0].enabled)
        self.assertTrue(pads[0].connected)

    def test_two_inputs_of_one_device_are_one_pad(self):
        pad = self.sys.usb("3-2", "054c", "0268", "Pad")
        self.sys.input(pad, 33, GAMEPAD_MASK)
        self.sys.input(pad, 35, GAMEPAD_MASK)
        self.assertEqual(len(find_pads(self.sys.root)), 1)

    def test_pad_behind_hub_resolves_to_its_own_port(self):
        hub = self.sys.usb("3-2", "05e3", "0610", "Hub", cls="09")
        pad = self.sys.usb("3-2.1", "045e", "028e", "Xbox 360 Controller", parent=hub)
        self.sys.input(pad, 7, GAMEPAD_MASK)
        pads = find_pads(self.sys.root)
        self.assertEqual([p.busid for p in pads], ["3-2.1"])

    def test_disabled_pad_is_listed_from_known(self):
        pad = self.sys.usb("3-2", "054c", "0268", "PLAYSTATION(R)3 Controller", authorized="0")
        # No input node: a deauthorized device exposes none.
        self.assertEqual(find_pads(self.sys.root), [])  # not known yet
        pads = find_pads(self.sys.root, known={"054c:0268": "Remembered name"})
        self.assertEqual(len(pads), 1)
        self.assertFalse(pads[0].enabled)
        self.assertTrue(pads[0].connected)
        self.assertEqual(pads[0].busid, "3-2")
        self.assertEqual(pads[0].name, "PLAYSTATION(R)3 Controller")

    def test_unplugged_known_pad(self):
        pads = find_pads(self.sys.root, known={"054c:0268": "PS3 pad"})
        self.assertEqual(len(pads), 1)
        self.assertFalse(pads[0].connected)
        self.assertIsNone(pads[0].busid)
        self.assertEqual(pads[0].name, "PS3 pad")

    def test_known_hub_is_never_listed(self):
        self.sys.usb("3-2", "05e3", "0610", "Hub", cls="09", authorized="0")
        self.assertEqual(find_pads(self.sys.root, known={"05e3:0610": "Hub"}), [])

    def test_identical_pads_get_distinct_ids(self):
        a = self.sys.usb("3-1", "045e", "028e", "Xbox 360 Controller")
        b = self.sys.usb("3-4", "045e", "028e", "Xbox 360 Controller")
        self.sys.input(a, 1, GAMEPAD_MASK)
        self.sys.input(b, 2, GAMEPAD_MASK)
        idents = [p.ident for p in find_pads(self.sys.root)]
        self.assertEqual(idents, ["045e:028e@3-1", "045e:028e@3-4"])

    def test_non_usb_gamepad_is_ignored(self):
        # e.g. a Bluetooth pad: no USB ancestor with an idVendor.
        node = self.sys.root / "devices" / "virtual" / "input" / "input9"
        (node / "capabilities").mkdir(parents=True)
        (node / "capabilities" / "key").write_text(GAMEPAD_MASK + "\n")
        (self.sys.root / "class" / "input" / "input9").symlink_to(node)
        self.assertEqual(find_pads(self.sys.root), [])

    def test_missing_sysfs_does_not_crash(self):
        self.assertEqual(find_pads(Path(self._tmp.name) / "nope"), [])


class ConfigTests(unittest.TestCase):
    def test_remember_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "known.json"
            from padswitch.devices import Pad

            pads = [
                Pad("054c:0268", "PS3 pad", "3-2", True),
                Pad("045e:028e", "Gone", None, False),  # unplugged: not remembered
            ]
            known = config.remember(pads, path)
            self.assertEqual(known, {"054c:0268": "PS3 pad"})
            self.assertEqual(config.load_known(path), known)

    def test_imports_prototype_config_on_first_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "controller-switch.json").write_text(
                '{"target": "054c:0268", "names": {"054c:0268": "PS3 pad", "bad": "x"}}'
            )
            old = os.environ.get("XDG_CONFIG_HOME")
            os.environ["XDG_CONFIG_HOME"] = tmp
            try:
                self.assertEqual(config.load_known(), {"054c:0268": "PS3 pad"})
                # Once padswitch has its own file, the prototype's is ignored.
                config.remember([])  # nothing connected: still persists the import
                self.assertEqual(config.load_known(), {"054c:0268": "PS3 pad"})
                Path(tmp, "controller-switch.json").unlink()
                self.assertEqual(config.load_known(), {"054c:0268": "PS3 pad"})
            finally:
                if old is None:
                    del os.environ["XDG_CONFIG_HOME"]
                else:
                    os.environ["XDG_CONFIG_HOME"] = old

    def test_load_ignores_garbage(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "known.json"
            path.write_text('{"not-a-vidpid": "x", "054c:0268": 5, "045e:028e": "ok"}')
            self.assertEqual(config.load_known(path), {"045e:028e": "ok"})
            path.write_text("[1, 2]")
            self.assertEqual(config.load_known(path), {})
            path.write_text("not json")
            self.assertEqual(config.load_known(path), {})


if __name__ == "__main__":
    unittest.main()
