import pytest

from asus_aura.adapters.simulator import (
    ARMOURY_CRATE_COLOR,
    SCENARIOS,
    SimulatedAuraSdk,
    SimulatedDevice,
    build,
    shared,
)
from asus_aura.domain import gate
from asus_aura.domain.availability import UNSUPPORTED, Service
from asus_aura.domain.errors import ControlBusy, ControlFailed, GateRefused, SdkUnavailable


def test_the_desk_and_the_documented_order():
    clock = iter([1.0, 2.0, 3.0])
    sdk = build("1")
    sdk._clock = lambda: next(clock)
    a = sdk.availability()
    assert a.ok and a.sdk_version == "3.08.01.0" and sdk.calls == []
    with pytest.raises(GateRefused, match="SwitchMode"):
        sdk.devices()
    sdk.acquire()
    sdk.acquire()
    board, strip = sdk.devices()
    assert (board.lights, strip.lights) == (8, 30)
    sdk.write(board, [0x0000FF] * 8)
    sdk.write(board, [0x00FF00] * 8)
    assert sdk.sim_devices[0].colors == [0x00FF00] * 8 and sdk.sim_devices[0].applies == 2 and sdk.color_puts == 16
    assert sdk.calls[:2] == [gate.CREATE, gate.SWITCH_MODE] and gate.ENUMERATE in sdk.calls
    sdk.release()
    sdk.release()
    assert sdk.calls[-1] == gate.RELEASE_CONTROL and sdk.calls.count(gate.RELEASE_CONTROL) == 1
    assert sdk.sim_devices[0].colors == [ARMOURY_CRATE_COLOR] * 8  # Armoury Crate's profile is back
    assert all(gate.call_verdict(c) is None for c in sdk.calls)


def test_the_gate_and_pacing_apply():
    sdk = SimulatedAuraSdk(SimulatedDevice("Board", 0x00010000, 2), clock=lambda: 7.0)
    sdk.acquire()
    [board] = sdk.devices()
    with pytest.raises(GateRefused):
        sdk.write(board, [0])
    sdk.write(board, [0, 0])
    with pytest.raises(GateRefused, match="Apply"):
        sdk.write(board, [1, 1])
    from dataclasses import replace

    with pytest.raises(ControlFailed, match="not listed"):
        sdk.write(replace(board, id="x"), [0, 0])


def test_scenarios():
    assert set(SCENARIOS) == {"1", "multi", "stopped", "missing", "refuse", "busy", "real-status"}
    busy = build("busy")
    with pytest.raises(ControlBusy, match="another program"):
        busy.acquire()
    assert busy.calls == [] and not busy.created  # refused before anything is created
    multi = build("multi")
    multi.acquire()
    assert [d.name for d in multi.devices()] == ["AURA Mainboard", "AURA Addressable Strip", "AURA DRAM", "AURA DRAM"]
    with pytest.raises(SdkUnavailable, match="not running"):
        build("stopped").acquire()
    assert build("stopped").availability().service == Service.STOPPED
    with pytest.raises(SdkUnavailable, match="not installed"):
        build("missing").acquire()
    with pytest.raises(ControlFailed, match="SwitchMode"):
        build("refuse").acquire()
    assert build("real-status", lambda: UNSUPPORTED).availability() == UNSUPPORTED
    failing = SimulatedAuraSdk(SimulatedDevice("Board", 0x00010000, 1), fail_writes=True)
    failing.acquire()
    with pytest.raises(ControlFailed, match="Apply"):
        failing.write(failing.devices()[0], [0])
    assert shared("multi") is shared("multi") and shared("1") is not shared("multi")


def test_a_device_can_start_with_its_own_colours():
    assert SimulatedDevice("Board", 0x00010000, 2, colors=[1, 2]).colors == [1, 2]


def test_a_refused_switch_mode_is_still_handed_back():
    sdk = build("refuse")
    with pytest.raises(ControlFailed):
        sdk.acquire()
    assert sdk.created and not sdk.held
    sdk.release()
    assert sdk.calls[-1] == gate.RELEASE_CONTROL and not sdk.created


def test_listing_again_keeps_the_apply_floor():
    sdk = SimulatedAuraSdk(SimulatedDevice("Board", 0x00010000, 1), clock=lambda: 7.0)
    sdk.acquire()
    [board] = sdk.devices()
    sdk.write(board, [0])
    [board] = sdk.devices()
    with pytest.raises(GateRefused, match="Apply"):
        sdk.write(board, [1])
