"""Remembered controllers, stored as ``VID:PID -> name`` in the user's config dir."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Iterable

from .devices import VIDPID_RE, Pad


def config_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "padswitch" / "known.json"


def legacy_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return Path(base) / "controller-switch.json"


def _load_legacy(path: Path) -> Dict[str, str]:
    """The 0.0 prototype stored ``{"target": "VID:PID", "names": {"VID:PID": name}}``."""
    try:
        data = json.loads(path.read_text())
        names = data.get("names", {})
    except (OSError, ValueError, AttributeError):
        return {}
    if not isinstance(names, dict):
        return {}
    return {k: v for k, v in names.items() if isinstance(v, str) and VIDPID_RE.match(k)}


def load_known(path: Path = None) -> Dict[str, str]:
    default = path is None
    path = path or config_path()
    if default and not path.exists():
        # First run: pick up controllers remembered by the prototype, if any.
        return _load_legacy(legacy_path())
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        k: v for k, v in data.items() if isinstance(v, str) and VIDPID_RE.match(k)
    }


def remember(pads: Iterable[Pad], path: Path = None) -> Dict[str, str]:
    """Add every currently connected controller to the known list."""
    default = path is None
    path = path or config_path()
    known = load_known(None if default else path)
    changed = default and not path.exists() and bool(known)  # persist the import
    for pad in pads:
        if pad.connected and known.get(pad.vidpid) != pad.name:
            known[pad.vidpid] = pad.name
            changed = True
    if changed:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(known, indent=2, sort_keys=True) + "\n")
        except OSError:
            pass  # remembering is a convenience; never fail because of it
    return known
