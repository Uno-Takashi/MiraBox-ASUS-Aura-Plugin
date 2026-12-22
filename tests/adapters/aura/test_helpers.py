"""The other SDK adapters: "not supported", the dry run, the system choice and the binding report."""

from __future__ import annotations

import io
import sys

import pytest

from asus_aura.adapters import aura
from asus_aura.adapters.aura.com import ComAuraSdk
from asus_aura.adapters.aura.dry_run import DryRunSdk
from asus_aura.adapters.aura.unsupported import UnsupportedSdk
from asus_aura.domain.availability import UNSUPPORTED, Availability
from asus_aura.domain.errors import GateRefused, NotSupported
from tests.factories import BOARD, READY


def test_unsupported_refuses_everything_but_the_availability():
    sdk = UnsupportedSdk("linux")
    assert sdk.availability() == UNSUPPORTED
    for call in (sdk.acquire, sdk.devices, lambda: sdk.write(BOARD, [0] * 8)):
        with pytest.raises(NotSupported, match="linux"):
            call()
    sdk.release()


def test_the_system_choice():
    assert isinstance(aura.system_sdk("linux"), UnsupportedSdk)
    assert aura.system_probe("darwin")() == UNSUPPORTED
    assert isinstance(aura.system_sdk("win32"), ComAuraSdk)  # creating the adapter touches nothing
    if sys.platform != "win32":
        with pytest.raises(ModuleNotFoundError):
            aura.system_probe("win32")()  # winreg: the Windows probes load only on Windows, when called


def test_the_dry_run_says_every_call_and_makes_none():
    out = io.StringIO()
    sdk = DryRunSdk(lambda: READY, out)
    assert sdk.availability() == READY
    sdk.acquire()
    sdk.acquire()
    devices = sdk.devices()
    sdk.write(devices[1], [0x0000FF] * 30)
    sdk.write(devices[0], list(range(8)))
    sdk.release()
    sdk.release()
    text = out.getvalue()
    assert text.count("SwitchMode") == 1 and "Enumerate(0)" in text and "ReleaseControl(0)" in text
    assert "30 LEDs of AURA Addressable Strip (#FF0000)" in text and "and 5 more" in text
    assert all(line.startswith(("dry run: would", "    ")) for line in text.splitlines())
    with pytest.raises(GateRefused):
        sdk.write(devices[0], [0x1000000] * 8)  # the gate still applies


def test_the_binding_report():
    unregistered = Availability(registered=False)

    class Api:
        def __init__(self, problems=None, fail=None):
            self.problems, self.fail = problems or [], fail

        def layout_mismatches(self, path):
            if self.fail:
                raise self.fail
            return self.problems

    report = aura.binding_report
    assert report(READY, "linux")["error"].startswith("the binding exists only on Windows")
    assert report(READY, "win32", lambda: Api()) == {"loaded": True, "matches": True, "problems": [], "error": ""}
    assert report(READY, "win32", lambda: Api(["x"]))["matches"] is False
    assert report(unregistered, "win32", lambda: Api())["matches"] is None
    assert "cannot read" in report(READY, "win32", lambda: Api(fail=OSError("no typelib")))["error"]

    def missing():
        raise ImportError("comtypes")

    assert report(READY, "win32", missing) == {
        "loaded": False,
        "matches": None,
        "problems": [],
        "error": "Aura SDK binding missing: comtypes",
    }


def test_the_windows_modules_load_lazily(monkeypatch):
    import types

    from asus_aura.adapters.aura import com

    calls = []
    probe_module = types.SimpleNamespace(probe=lambda: READY)
    api_module = types.SimpleNamespace(initialize_thread=lambda: calls.append("init"))
    monkeypatch.setitem(sys.modules, "asus_aura.adapters.aura.windows_probe", probe_module)
    monkeypatch.setitem(sys.modules, "asus_aura.adapters.aura.aura_api", api_module)
    monkeypatch.setattr(aura, "windows_probe", probe_module, raising=False)
    monkeypatch.setattr(aura, "aura_api", api_module, raising=False)
    assert aura.system_probe("win32")() == READY
    assert com.load_api() is api_module and calls == []  # the worker initialises COM itself, and counts it


def test_abandon_in_the_other_adapters():
    UnsupportedSdk("linux").abandon()
    out = io.StringIO()
    sdk = DryRunSdk(lambda: READY, out)
    sdk.abandon()  # nothing created: nothing said
    assert out.getvalue() == ""
    sdk.acquire()
    sdk.abandon()
    assert "without ReleaseControl" in out.getvalue() and "ReleaseControl(0)" not in out.getvalue()
