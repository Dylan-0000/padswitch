import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from padswitch import cli
from padswitch.devices import Pad


def pads():
    return [
        Pad("045e:028e", "Xbox 360 Controller", "3-1", True, "045e:028e@3-1"),
        Pad("045e:028e", "Xbox 360 Controller", "3-4", False, "045e:028e@3-4"),
        Pad("054c:0268", "PLAYSTATION(R)3 Controller", "3-2", True, "054c:0268"),
        Pad("0079:0006", "Retro Pad", None, False, "0079:0006"),
    ]


class SelectTests(unittest.TestCase):
    def test_single_pad_needs_no_selector(self):
        one = [pads()[2]]
        self.assertIs(cli.select(one, None), one[0])

    def test_several_pads_require_a_selector(self):
        with self.assertRaises(cli.SelectError):
            cli.select(pads(), None)

    def test_no_pads(self):
        with self.assertRaises(cli.SelectError):
            cli.select([], "anything")

    def test_by_ident_vidpid_number_and_name(self):
        p = pads()
        self.assertIs(cli.select(p, "045e:028e@3-4"), p[1])
        self.assertIs(cli.select(p, "054c:0268"), p[2])
        self.assertIs(cli.select(p, "4"), p[3])
        self.assertIs(cli.select(p, "playstation"), p[2])
        self.assertIs(cli.select(p, "RETRO"), p[3])

    def test_ambiguous_and_unknown(self):
        p = pads()
        for sel in ("045e:028e", "xbox", "controller"):
            with self.assertRaises(cli.SelectError, msg=sel):
                cli.select(p, sel)
        with self.assertRaises(cli.SelectError):
            cli.select(p, "99")
        with self.assertRaises(cli.SelectError):
            cli.select(p, "nothing-matches")


class MainTests(unittest.TestCase):
    def run_cli(self, argv, found=None):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "current_pads", return_value=found if found is not None else pads()), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_list_table_and_json(self):
        code, out, _ = self.run_cli(["list"])
        self.assertEqual(code, 0)
        self.assertIn("unplugged", out)
        code, out, _ = self.run_cli(["list", "--json"])
        data = json.loads(out)
        self.assertEqual(len(data), 4)
        self.assertEqual(data[2]["id"], "054c:0268")
        self.assertIs(data[3]["connected"], False)

    def test_list_without_pads_is_a_failure(self):
        code, _, err = self.run_cli(["list"], found=[])
        self.assertEqual(code, 1)
        self.assertTrue(err)

    def test_status_exit_codes(self):
        code, out, _ = self.run_cli(["status", "054c:0268"])
        self.assertEqual((code, out.strip()), (0, "on"))
        code, out, _ = self.run_cli(["status", "045e:028e@3-4"])
        self.assertEqual((code, out.strip()), (1, "off"))
        code, out, _ = self.run_cli(["status", "retro"])
        self.assertEqual((code, out.strip()), (1, "unplugged"))

    def test_on_off_call_set_enabled(self):
        with mock.patch.object(cli, "set_enabled") as se:
            code, out, _ = self.run_cli(["off", "054c:0268"])
            self.assertEqual(code, 0)
            se.assert_called_once()
            self.assertIs(se.call_args[0][1], False)
        with mock.patch.object(cli, "set_enabled") as se:
            self.run_cli(["on", "054c:0268"])
            self.assertIs(se.call_args[0][1], True)

    def test_toggle_flips_current_state(self):
        with mock.patch.object(cli, "set_enabled") as se, \
                mock.patch.object(cli, "is_enabled", return_value=True):
            self.run_cli(["toggle", "054c:0268"])
            self.assertIs(se.call_args[0][1], False)

    def test_control_error_is_reported(self):
        with mock.patch.object(cli, "set_enabled", side_effect=cli.ControlError("auth_cancelled")):
            code, _, err = self.run_cli(["off", "054c:0268"])
        self.assertEqual(code, 1)
        self.assertIn("padswitch:", err)

    def test_selection_error_exit_code(self):
        code, _, err = self.run_cli(["off"])  # several pads, no selector
        self.assertEqual(code, 2)
        self.assertIn("054c:0268", err)


if __name__ == "__main__":
    unittest.main()
