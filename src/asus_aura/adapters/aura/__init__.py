"""The Aura SDK adapter: implementations of the application's `AuraSdk` port.

- `com`: ASUS's Aura SDK (COM class `aura.sdk.1`) on a COM worker thread, every call through the write gate;
  `aura_api` holds the comtypes interface definitions (static, only the six interfaces the plugin may use)
- `windows_probe`: the read-only availability probes (registry, service control manager, file version)
- `lock`, `windows_lock`: the control lock (one program of this plugin holds the lighting at a time)
- `dry_run`: prints the calls a command would make, through the gate, and creates nothing
- `unsupported`: everywhere but Windows
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

from ...domain.availability import UNSUPPORTED, Availability


def system_probe(platform: str | None = None) -> Callable[[], Availability]:
    """The availability probe of this system (reads only)."""
    if (platform or sys.platform) == "win32":

        def probe() -> Availability:
            from .windows_probe import probe as windows

            return windows()

        return probe
    return lambda: UNSUPPORTED


def system_sdk(platform: str | None = None) -> Any:
    """The Aura SDK of this system: the COM binding on Windows, "not supported" elsewhere."""
    platform = platform or sys.platform
    if platform == "win32":
        from .com import ComAuraSdk
        from .windows_lock import NamedMutex

        return ComAuraSdk(probe=system_probe(platform), lock=NamedMutex())
    from .unsupported import UnsupportedSdk

    return UnsupportedSdk(platform)


def binding_report(availability: Availability, platform: str | None = None, load: Callable[[], Any] | None = None):
    """Whether the comtypes binding loads, and whether its declarations match the installed SDK's type library
    (read as data: no SDK object is created). Returns {"loaded", "matches", "problems", "error"}."""
    if (platform or sys.platform) != "win32":
        return {"loaded": False, "matches": None, "problems": [], "error": "the binding exists only on Windows"}
    try:
        api = load() if load is not None else _load_binding()
    except Exception as e:
        return {"loaded": False, "matches": None, "problems": [], "error": f"Aura SDK binding missing: {e}"}
    if not availability.registered:
        return {"loaded": True, "matches": None, "problems": [], "error": ""}
    try:
        problems = api.layout_mismatches(availability.sdk_path)
    except Exception as e:
        return {"loaded": True, "matches": None, "problems": [], "error": f"cannot read the type library: {e}"}
    return {"loaded": True, "matches": not problems, "problems": problems, "error": ""}


def _load_binding() -> Any:  # pragma: no cover - Windows only, see tests/adapters/aura/test_windows_live.py
    from . import aura_api

    return aura_api
