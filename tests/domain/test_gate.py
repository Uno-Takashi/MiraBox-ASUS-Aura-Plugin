import pytest

from asus_aura.domain import gate
from asus_aura.domain.errors import GateRefused


def test_only_the_documented_calls_pass():
    for call in gate.ALLOWED_CALLS:
        assert gate.call_verdict(call) is None
    for call in gate.NEVER:
        assert "never" in gate.call_verdict(call)
    assert "not an allowed" in gate.call_verdict("IAuraSdk2.Something")
    assert not gate.ALLOWED_CALLS & gate.NEVER
    assert gate.WRITES == {gate.SWITCH_MODE, gate.RELEASE_CONTROL, gate.SET_COLOR, gate.APPLY}


def test_the_firmware_and_internal_members_are_named_refused():
    for call in ("create asus.aura", "IAuraMbHal.SetBiosOnOff", "IAuraDevice.SetMode", "IAuraRgbLight.Red.put"):
        assert gate.call_verdict(call) is not None


def test_arguments_control_and_types():
    assert gate.enumerate_verdict(0) is None and gate.enumerate_verdict(0x00010000) is not None
    assert gate.release_verdict(0) is None and gate.release_verdict(1) is not None
    assert gate.control_verdict(False, gate.SET_COLOR) is not None
    assert gate.control_verdict(False, gate.SWITCH_MODE) is None and gate.control_verdict(True, gate.APPLY) is None
    assert gate.device_verdict(0x00070000) is None and gate.device_verdict(0x00F00000) is not None


def test_colours_and_frames():
    assert gate.color_verdict(0) is None and gate.color_verdict(0xFFFFFF) is None
    for bad in (-1, 0x1000000, True, 1.5, "1"):
        assert gate.color_verdict(bad) is not None
    assert gate.frame_verdict(0x00010000, 2, [0, 0xFFFFFF]) is None
    assert "2 colours for 3 LEDs" in gate.frame_verdict(0x00010000, 3, [0, 0])
    assert gate.frame_verdict(0x00010000, 2, [0, 0x1000000]) is not None
    assert gate.frame_verdict(0x00F00000, 1, [0]) is not None


def test_pacing():
    assert gate.apply_verdict(1.0, None) is None and gate.apply_verdict(1.0, 0.9) is None
    assert gate.apply_verdict(1.0, 0.99) is not None
    assert gate.apply_verdict(1.0, 0.95, minimum=gate.FRAME_INTERVAL) is not None
    assert gate.MIN_APPLY_INTERVAL < gate.FRAME_INTERVAL


def test_require():
    gate.require(None)
    with pytest.raises(GateRefused, match="no"):
        gate.require("no")
