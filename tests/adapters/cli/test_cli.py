"""The command line on the simulator, a dry run and fakes: commands, JSON, exit codes, the hand-back."""

from __future__ import annotations

import io
import json

import pytest

from asus_aura.adapters.cli import app
from asus_aura.adapters.simulator import ARMOURY_CRATE_COLOR, build
from asus_aura.domain import gate
from asus_aura.domain.availability import UNSUPPORTED, Availability, Service
from asus_aura.domain.errors import AuraError, ControlFailed, InvalidValue
from tests.factories import READY

GOOD_BINDING = {"loaded": True, "matches": True, "problems": [], "error": ""}


def run(argv, sdk=None, report=None, sleep=None):
    out, err = io.StringIO(), io.StringIO()
    slept = []
    code = app.main(argv, out, err, sdk=sdk or build("1"), sleep=sleep or slept.append,
                    report=report or (lambda a: GOOD_BINDING))  # fmt: skip
    return code, out.getvalue(), err.getvalue(), slept


def test_doctor_reads_only():
    sdk = build("1")
    code, out, _, _ = run(["doctor"], sdk)
    assert code == 0 and "ready (nothing was created or changed)" in out and sdk.calls == []
    code, out, _, _ = run(["doctor", "--json"], sdk)
    data = json.loads(out)
    assert data["ok"] and data["availability"]["sdk_version"] == "3.08.01.0" and data["binding"] == GOOD_BINDING
    mismatch = {"loaded": True, "matches": False, "problems": ["IAuraSdk2: differs"], "error": ""}
    code, out, _, _ = run(["doctor"], sdk, report=lambda a: mismatch)
    assert code == app.EXIT_ERROR and "IAuraSdk2: differs" in out
    unreadable = {"loaded": True, "matches": None, "problems": [], "error": "cannot read the type library: x"}
    code, out, _, _ = run(["doctor"], sdk, report=lambda a: unreadable)
    assert code == 0 and "cannot read the type library" in out
    code, out, _, _ = run(["doctor"], build("stopped"), report=lambda a: GOOD_BINDING)
    assert code == app.EXIT_UNAVAILABLE and "not running" in out
    code, out, _, _ = run(["doctor"], build("real-status", lambda: UNSUPPORTED),
                          report=lambda a: {"loaded": False, "matches": None, "problems": [], "error": ""})  # fmt: skip
    assert code == app.EXIT_NOT_SUPPORTED and "not Windows" in out and "missing" in out


def test_list_takes_control_and_hands_it_back():
    sdk = build("multi")
    code, out, _, slept = run(["list"], sdk)
    assert code == 0 and "00070000-aura-dram-2  AURA DRAM (DRAM, 8 LEDs)" in out and "Future" not in out
    assert sdk.calls[0] == gate.CREATE and sdk.calls[-1] == gate.RELEASE_CONTROL and slept == []
    code, out, _, slept = run(["list", "--json", "--hold", "2"], sdk)
    assert [d["label"] for d in json.loads(out.split("holding")[0])][2:] == ["DRAM 1", "DRAM 2"] and slept == [2.0]
    empty = build("1")
    empty.sim_devices = []
    assert "no device of an allowed type" in run(["list"], empty)[1]


def test_set_off_and_the_hold():
    sdk = build("1")
    code, out, _, slept = run(["set", "#ff0000", "--brightness", "50", "--hold", "3"], sdk)
    assert code == 0 and out.startswith("#800000 (#FF0000 at 50 %)") and slept == [3.0]
    assert sdk.sim_devices[0].colors == [ARMOURY_CRATE_COLOR] * 8  # released at the end: Armoury Crate's again
    code, out, _, _ = run(["set", "#00ff00", "--target", "00010000-aura-mainboard-1", "--json"], sdk)
    look = json.loads(out)["look"]
    assert look["color"] == look["shown"] == "#00FF00" and len(json.loads(out)["devices"]) == 1
    code, out, _, _ = run(["off"], sdk)
    assert code == 0 and out.startswith("off:")

    def interrupted(seconds):
        raise KeyboardInterrupt

    code, out, _, _ = run(["set", "#ffffff", "--hold", "60"], sdk, sleep=interrupted)
    assert code == 0 and "ended early" in out and sdk.calls[-1] == gate.RELEASE_CONTROL


def test_no_release_leaves_it_to_the_sdk():
    sdk = build("1")
    code, out, _, _ = run(["set", "#0000ff", "--no-release"], sdk)
    assert code == 0 and "ended without ReleaseControl" in out and gate.RELEASE_CONTROL not in sdk.calls


def test_effect_measures_the_writes(monkeypatch):
    sdk = build("1")
    code, out, _, _ = run(["effect", "rainbow", "--seconds", "0.2", "--json"], sdk)
    data = json.loads(out)
    assert code == 0 and data["effect"] == "rainbow" and data["frames"] >= 2 and data["fps"] > 0
    code, out, _, _ = run(["effect", "color cycle", "--seconds", "0.1", "--speed", "fast"], build("1"))
    assert code == 0 and out.startswith("cycle:")


def test_release_takes_and_hands_back():
    sdk = build("1")
    code, out, _, _ = run(["release"], sdk)
    assert code == 0 and sdk.calls[:2] == [gate.CREATE, gate.SWITCH_MODE] and sdk.calls[-1] == gate.RELEASE_CONTROL


def test_exit_codes():
    assert run(["list"], build("stopped"))[0] == app.EXIT_UNAVAILABLE
    assert run(["list"], build("refuse"))[0] == app.EXIT_CONTROL
    assert run(["list"], build("real-status", lambda: UNSUPPORTED))[0] == app.EXIT_NOT_SUPPORTED
    code, _, err, _ = run(["set", "red"])
    assert code == app.EXIT_INVALID and "invalid value" in err
    assert run(["set", "#ffffff", "--brightness", "101"])[0] == app.EXIT_INVALID
    assert run(["effect", "sparkle"])[0] == app.EXIT_INVALID
    assert run(["effect", "rainbow", "--speed", "warp"])[0] == app.EXIT_INVALID
    assert run(["effect", "rainbow", "--seconds", "x"])[0] == app.EXIT_INVALID
    assert run(["effect", "rainbow", "--seconds", "9999"])[0] == app.EXIT_INVALID
    assert run(["set", "#ffffff", "--target", "nope"])[0] == app.EXIT_NO_DEVICE
    assert app.exit_code(AuraError("x")) == app.EXIT_ERROR
    assert (
        app.exit_code(ControlFailed("x")) == app.EXIT_CONTROL and app.exit_code(InvalidValue("x")) == app.EXIT_INVALID
    )


def test_a_failing_release_is_reported_after_the_command():
    sdk = build("1")

    def broken():
        raise ControlFailed("busy")

    sdk.release = broken
    code, _, err, _ = run(["set", "#ffffff"], sdk)
    assert code == 0 and "releasing: busy" in err


def test_the_dry_run(monkeypatch):
    monkeypatch.setattr("asus_aura.adapters.aura.system_probe", lambda platform=None: lambda: READY)
    out, err = io.StringIO(), io.StringIO()
    code = app.main(["--dry-run", "set", "#ff0000", "--hold", "5"], out, err)
    text = out.getvalue()
    assert code == 0 and "the real Aura SDK here: ready" in text and "would keep control for 5 s" in text
    assert "SwitchMode" in text and "ReleaseControl(0)" in text
    out = io.StringIO()
    assert app.main(["--dry-run", "effect", "breathing", "--seconds", "30"], out, err) == 0
    assert "would draw breathing on 2 device(s) for 30 s" in out.getvalue()
    out = io.StringIO()
    assert app.main(["--dry-run", "set", "#ff0000", "--no-release"], out, err) == 0
    assert "ended without" not in out.getvalue()


def test_the_simulator_flag_and_the_environment(monkeypatch):
    monkeypatch.setenv("ASUS_AURA_SIMULATOR", "multi")
    out, err = io.StringIO(), io.StringIO()
    assert app.main(["--simulator", "list", "--json"], out, err) == 0 and len(json.loads(out.getvalue())) == 4
    monkeypatch.setenv("ASUS_AURA_SIMULATOR", "")
    out = io.StringIO()
    assert app.main(["--simulator", "list", "--json"], out, err) == 0 and len(json.loads(out.getvalue())) == 2
    monkeypatch.setenv("ASUS_AURA_SIMULATOR", "mutli")
    err = io.StringIO()
    assert app.main(["list"], io.StringIO(), err) == app.EXIT_USAGE and "mutli" in err.getvalue()


def test_doctor_uses_the_real_report_by_default(monkeypatch):
    monkeypatch.setattr("asus_aura.adapters.aura.binding_report", lambda a: GOOD_BINDING)
    out = io.StringIO()
    assert app.main(["doctor"], out, io.StringIO(), sdk=build("1")) == 0


def test_run_and_version(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["asus-aura", "--simulator", "list"])
    with pytest.raises(SystemExit) as e:
        app.run()
    assert e.value.code == 0 and "aura-mainboard" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        app.main(["--version"])
    assert "asus-aura 0.1.0" in capsys.readouterr().out


def test_availability_json():
    data = app.availability_json(Availability(registered=True, service=Service.STOPPED))
    assert data["service"] == "stopped" and not data["ok"] and "not running" in data["reason"]


def test_run_on_a_console_without_reconfigure(monkeypatch):
    out = io.StringIO()  # has no reconfigure()
    monkeypatch.setattr("sys.stdout", out)
    monkeypatch.setattr("sys.argv", ["asus-aura", "--simulator", "list"])
    with pytest.raises(SystemExit) as e:
        app.run()
    assert e.value.code == 0 and "aura-mainboard" in out.getvalue()


def test_ctrl_c_while_taking_control_hands_back():
    """Ctrl+C arriving as the SDK finishes SwitchMode: the command still hands control back."""
    sdk = build("1")
    real_acquire = sdk.acquire

    def acquire():
        real_acquire()  # SwitchMode done on the worker...
        raise KeyboardInterrupt  # ...and Ctrl+C is delivered as the call returns

    sdk.acquire = acquire
    code, _, err, _ = run(["list"], sdk)
    assert code == app.EXIT_INTERRUPTED and "interrupted" in err
    assert sdk.calls[-1] == gate.RELEASE_CONTROL and not sdk.held and not sdk.created


def test_ctrl_c_while_writing_hands_back():
    sdk = build("1")

    def interrupted(device, colors):
        raise KeyboardInterrupt

    sdk.write = interrupted
    code, _, _, _ = run(["set", "#ff0000"], sdk)
    assert code == app.EXIT_INTERRUPTED and sdk.calls[-1] == gate.RELEASE_CONTROL


def test_the_command_line_refuses_while_the_plugin_holds_the_lighting():
    code, _, err, _ = run(["set", "#ff0000"], build("busy"))
    assert code == app.EXIT_CONTROL and "another program" in err


def test_no_release_drops_the_sdk_object_without_release_control():
    sdk = build("1")
    code, out, _, _ = run(["set", "#0000ff", "--no-release"], sdk)
    assert code == 0 and sdk.abandoned and gate.RELEASE_CONTROL not in sdk.calls and "was dropped" in out


def test_a_failing_abandon_is_reported():
    sdk = build("1")

    def broken():
        raise ControlFailed("worker stuck")

    sdk.abandon = broken
    code, _, err, _ = run(["set", "#0000ff", "--no-release"], sdk)
    assert code == 0 and "dropping the SDK: worker stuck" in err
