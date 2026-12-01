import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from padswitch import install
from padswitch.install import InstallError


class InstallTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_destdir_staging_layout(self):
        stage = self.tmp / "stage"
        files = install.install("/usr", str(stage))
        for rel in (
            "usr/bin/padswitch",
            "usr/libexec/padswitch-helper",
            "usr/share/padswitch/padswitch/cli.py",
            "usr/share/padswitch/padswitch/privileged.py",
            "usr/share/applications/padswitch.desktop",
            "usr/share/icons/hicolor/scalable/apps/padswitch.svg",
            "usr/share/icons/hicolor/scalable/apps/padswitch-off.svg",
        ):
            self.assertTrue((stage / rel).is_file(), rel)
        self.assertTrue(files)
        self.assertFalse(list(stage.rglob("__pycache__")))

        helper = (stage / "usr/libexec/padswitch-helper").read_text()
        # The recorded path is the final one (/usr/...), not the staging one.
        self.assertIn('_pkg = "/usr/share/padswitch"', helper)
        self.assertNotIn("@PKGDIR@", helper)
        self.assertNotIn(str(stage), helper)
        self.assertIn('/usr/share/padswitch', (stage / "usr/bin/padswitch").read_text())

    def test_permissions_are_not_writable_by_others(self):
        stage = self.tmp / "stage"
        install.install("/usr", str(stage))
        for path in stage.rglob("*"):
            mode = path.stat().st_mode
            self.assertFalse(mode & (stat.S_IWGRP | stat.S_IWOTH), path)
        self.assertTrue(os.access(stage / "usr/libexec/padswitch-helper", os.X_OK))
        self.assertTrue(os.access(stage / "usr/bin/padswitch", os.X_OK))

    def test_real_install_into_a_prefix_actually_runs(self):
        prefix = self.tmp / "prefix"
        install.install(str(prefix), "", check_root=False)
        env = {**os.environ}
        env.pop("PYTHONPATH", None)
        out = subprocess.run(
            [str(prefix / "bin/padswitch"), "--version"], capture_output=True, text=True, env=env
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("padswitch", out.stdout)
        helper = subprocess.run(
            [str(prefix / "libexec/padswitch-helper")], capture_output=True, text=True, env=env
        )
        self.assertEqual(helper.returncode, 2)
        self.assertIn("usage", helper.stderr)

    def test_reinstall_replaces_old_files(self):
        stage = self.tmp / "stage"
        install.install("/usr", str(stage))
        stale = stage / "usr/share/padswitch/padswitch/stale.py"
        stale.write_text("x")
        install.install("/usr", str(stage))
        self.assertFalse(stale.exists())

    def test_uninstall_removes_everything(self):
        stage = self.tmp / "stage"
        install.install("/usr", str(stage))
        install.uninstall("/usr", str(stage))
        self.assertEqual([p for p in stage.rglob("*") if p.is_file()], [])

    def test_requires_root_without_destdir(self):
        if os.geteuid() == 0:
            self.skipTest("running as root")
        with self.assertRaises(InstallError) as ctx:
            install.install(str(self.tmp / "p"), "")
        self.assertEqual(str(ctx.exception), "need_root")
        with self.assertRaises(InstallError):
            install.uninstall(str(self.tmp / "p"), "")


if __name__ == "__main__":
    unittest.main()
