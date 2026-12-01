"""System-wide install and uninstall, with no ``make`` required.

This is the single source of truth for what gets installed where: the Makefile,
the .deb and .rpm builders and ``padswitch install`` (used by AppImage and
checkout users) all call it.

It only works from a *bundle*: a tree that has the same layout as the source
checkout (``src/padswitch``, ``libexec/padswitch-helper``, ``data/``), which is
what a checkout, the AppImage and the packaging scripts all provide.

Everything is installed root-owned on purpose: ``pkexec`` must never run a file
that an unprivileged user can modify.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import List

ICONS = ("padswitch.svg", "padswitch-off.svg")


class InstallError(Exception):
    pass


def bundle_root() -> Path:
    """Directory that contains src/, libexec/ and data/ (the checkout root)."""
    root = Path(__file__).resolve().parents[2]
    if not (root / "libexec" / "padswitch-helper").is_file():
        raise InstallError("not_a_bundle")
    return root


def _write(path: Path, data: bytes, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    path.chmod(mode)


def _paths(prefix: str, destdir: str) -> dict:
    prefix = "/" + prefix.strip("/")
    base = Path(destdir + prefix) if destdir else Path(prefix)
    return {
        "pkgdir_real": prefix + "/share/padswitch",  # path recorded inside files
        "pkgdir": base / "share" / "padswitch",
        "wrapper": base / "bin" / "padswitch",
        "helper": base / "libexec" / "padswitch-helper",
        "desktop": base / "share" / "applications" / "padswitch.desktop",
        "icondir": base / "share" / "icons" / "hicolor" / "scalable" / "apps",
        "base": base,
    }


def install(prefix: str = "/usr/local", destdir: str = "", check_root: bool = True) -> List[Path]:
    """Install the bundle under *prefix*.  With *destdir* set, files are staged
    there instead (for packaging) and no root is needed."""
    if check_root and not destdir and os.geteuid() != 0:
        raise InstallError("need_root")
    root = bundle_root()
    p = _paths(prefix, destdir)
    written: List[Path] = []

    # Directories are created with the caller's umask; never let a permissive
    # one make the root-owned tree group- or world-writable.
    old_umask = os.umask(0o022)
    try:
        return _install(root, p, destdir, written)
    finally:
        os.umask(old_umask)


def _install(root: Path, p: dict, destdir: str, written: List[Path]) -> List[Path]:

    # The python package (no caches), root-owned and read-only.
    target = p["pkgdir"] / "padswitch"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(
        root / "src" / "padswitch", target, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
    for d in [target, *[x for x in target.rglob("*") if x.is_dir()]]:
        d.chmod(0o755)
    for f in target.rglob("*"):
        if f.is_file():
            f.chmod(0o644)
            written.append(f)

    # Privileged helper: fill in the package location.
    template = (root / "libexec" / "padswitch-helper").read_text()
    if "@PKGDIR@" not in template:
        raise InstallError("helper template has no @PKGDIR@ placeholder")
    _write(p["helper"], template.replace("@PKGDIR@", p["pkgdir_real"]).encode(), 0o755)
    written.append(p["helper"])

    wrapper = (
        "#!/bin/sh\n"
        f'PYTHONPATH="{p["pkgdir_real"]}${{PYTHONPATH:+:$PYTHONPATH}}" exec python3 -m padswitch "$@"\n'
    )
    _write(p["wrapper"], wrapper.encode(), 0o755)
    written.append(p["wrapper"])

    _write(p["desktop"], (root / "data" / "padswitch.desktop").read_bytes(), 0o644)
    written.append(p["desktop"])
    for icon in ICONS:
        _write(p["icondir"] / icon, (root / "data" / "icons" / icon).read_bytes(), 0o644)
        written.append(p["icondir"] / icon)

    if not destdir:
        _refresh_caches(p["base"])
    return written


def uninstall(prefix: str = "/usr/local", destdir: str = "", check_root: bool = True) -> None:
    if check_root and not destdir and os.geteuid() != 0:
        raise InstallError("need_root")
    p = _paths(prefix, destdir)
    shutil.rmtree(p["pkgdir"], ignore_errors=True)
    for key in ("wrapper", "helper", "desktop"):
        p[key].unlink(missing_ok=True)
    for icon in ICONS:
        (p["icondir"] / icon).unlink(missing_ok=True)
    if not destdir:
        _refresh_caches(p["base"])


def _refresh_caches(base: Path) -> None:
    """Best effort: nothing here is essential."""
    for cmd in (
        ["gtk-update-icon-cache", "-q", "-t", str(base / "share" / "icons" / "hicolor")],
        ["update-desktop-database", "-q", str(base / "share" / "applications")],
    ):
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        except (OSError, subprocess.SubprocessError):
            pass
