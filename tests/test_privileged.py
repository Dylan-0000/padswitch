import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from padswitch.privileged import HelperError, apply, main

from .fakesys import GAMEPAD_MASK, KEYBOARD_MASK, FakeSys


class PrivilegedTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.sys = FakeSys(Path(self._tmp.name))
        pad = self.sys.usb("3-2", "054c", "0268", "Pad")
        self.sys.input(pad, 33, GAMEPAD_MASK)
        kb = self.sys.usb("1-7", "1a2c", "9209", "Keyboard")
        self.sys.input(kb, 4, KEYBOARD_MASK)
        self.sys.usb("1-1", "05e3", "0610", "Hub", cls="09")

    def apply(self, busid, vidpid, value):
        apply(busid, vidpid, value, self.sys.root)

    def test_disable_and_enable_a_pad(self):
        self.apply("3-2", "054c:0268", "0")
        self.assertEqual(self.sys.authorized("3-2"), "0")
        self.apply("3-2", "054c:0268", "1")
        self.assertEqual(self.sys.authorized("3-2"), "1")

    def test_can_reenable_after_the_input_node_is_gone(self):
        self.apply("3-2", "054c:0268", "0")
        (self.sys.root / "class" / "input" / "input33").unlink()  # kernel removes it
        self.apply("3-2", "054c:0268", "1")
        self.assertEqual(self.sys.authorized("3-2"), "1")

    def test_refuses_to_disable_a_keyboard(self):
        with self.assertRaisesRegex(HelperError, "not a game controller"):
            self.apply("1-7", "1a2c:9209", "0")
        self.assertEqual(self.sys.authorized("1-7"), "1")

    def test_refuses_hubs_in_both_directions(self):
        for value in ("0", "1"):
            with self.assertRaisesRegex(HelperError, "hub"):
                self.apply("1-1", "05e3:0610", value)

    def test_refuses_wrong_vidpid(self):
        with self.assertRaisesRegex(HelperError, "expected"):
            self.apply("3-2", "045e:028e", "0")
        self.assertEqual(self.sys.authorized("3-2"), "1")

    def test_rejects_malformed_arguments(self):
        bad_busids = ["../../etc", "3-2/../1-7", "3-2; rm", "", "usb3", "3-2\n", "-1-2"]
        for busid in bad_busids:
            with self.assertRaisesRegex(HelperError, "bus id"):
                self.apply(busid, "054c:0268", "0")
        for vidpid in ["054C:0268", "054c0268", "054c:02", "zzzz:zzzz", ""]:
            with self.assertRaisesRegex(HelperError, "VID:PID"):
                self.apply("3-2", vidpid, "0")
        for value in ["2", "", "on", "01"]:
            with self.assertRaisesRegex(HelperError, "0 or 1"):
                self.apply("3-2", "054c:0268", value)

    def test_unknown_device(self):
        with self.assertRaisesRegex(HelperError, "no USB device"):
            self.apply("9-9", "054c:0268", "0")


class MainTests(unittest.TestCase):
    def run_main(self, argv):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = main(argv)
        return code, err.getvalue()

    def test_usage_errors(self):
        for argv in ([], ["set"], ["set", "3-2", "054c:0268"], ["unset", "3-2", "054c:0268", "0"],
                     ["set", "3-2", "054c:0268", "0", "extra"]):
            code, err = self.run_main(argv)
            self.assertEqual(code, 2, argv)
            self.assertIn("usage", err)

    def test_helper_errors_exit_nonzero_without_traceback(self):
        code, err = self.run_main(["set", "../x", "054c:0268", "0"])
        self.assertEqual(code, 1)
        self.assertIn("invalid bus id", err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
