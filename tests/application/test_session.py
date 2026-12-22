import pytest

from asus_aura.application.session import AuraSession, EffectStats
from asus_aura.application.use_cases import summaries
from asus_aura.domain.devices import ALL
from asus_aura.domain.effects import frame
from asus_aura.domain.errors import DeviceNotFound
from asus_aura.domain.look import Effect, Look
from tests.application.fakes import FakeClock, FakeSdk
from tests.factories import BOARD, DRAM1, DRAM2, READY, STRIP, VIOLET


def test_devices_take_control_once_and_release_hands_it_back():
    sdk = FakeSdk(BOARD, STRIP)
    with AuraSession(sdk) as aura:
        assert aura.availability() == READY and sdk.calls == []
        assert aura.devices() == [BOARD, STRIP] and aura.devices() == [BOARD, STRIP]
        assert sdk.calls == ["acquire", "devices"] and aura.held
    assert sdk.calls[-1] == "release" and not aura.held
    aura.release()  # nothing held: nothing sent
    assert sdk.calls.count("release") == 1


def test_show_writes_one_frame_to_the_target():
    sdk = FakeSdk(BOARD, STRIP)
    aura = AuraSession(sdk)
    assert aura.show(VIOLET, STRIP.id) == [STRIP]
    assert sdk.writes() == [frame(VIOLET, 30)]
    aura.show(VIOLET, ALL)
    assert [c[1] for c in sdk.calls if isinstance(c, tuple)] == [STRIP.id, BOARD.id, STRIP.id]
    with pytest.raises(DeviceNotFound, match="nope"):
        aura.targets("nope")
    with pytest.raises(DeviceNotFound, match="no device"):
        AuraSession(FakeSdk()).targets()


def test_run_effect_paces_the_frames_and_measures_them():
    sdk, clock = FakeSdk(BOARD), FakeClock()
    frames = []
    stats = AuraSession(sdk, clock).run_effect(Look(effect=Effect.RAINBOW), 0.3, on_frame=frames.append)
    assert stats.frames == len(sdk.writes()) == 5 and frames == [1, 2, 3, 4, 5]
    assert clock.slept == [pytest.approx(0.06)] * 5 and stats.seconds == pytest.approx(0.3)
    assert stats.fps == pytest.approx(5 / 0.3) and stats.average_ms == 0 and stats.longest_ms == 0
    assert EffectStats(0, 0, 0, 0).fps == 0
    assert AuraSession(FakeSdk(BOARD), FakeClock()).run_effect(VIOLET, 0).frames == 0


def test_summaries():
    [b, d1, d2] = summaries([BOARD, DRAM1, DRAM2])
    assert (b.label, d1.label, d2.label) == ("MAINBOARD", "DRAM 1", "DRAM 2")
    assert b.name == "AURA Mainboard (Motherboard, 8 LEDs)" and (b.type, b.lights) == (0x00010000, 8)


def test_a_failed_take_is_handed_back():
    from asus_aura.domain.errors import ControlFailed

    sdk = FakeSdk(BOARD)
    sdk.fail["acquire"] = ControlFailed("SwitchMode refused")
    aura = AuraSession(sdk)
    with pytest.raises(ControlFailed):
        aura.devices()
    assert sdk.calls == ["acquire", "release"] and not aura.held


def test_each_device_is_paced_on_its_own_even_when_another_device_is_slow():
    """A slow Apply() of the first device must not make the next device's Apply() too soon (the gate refuses it)."""
    from asus_aura.adapters.simulator import build

    clock = FakeClock()
    sim = build("1")
    sim._clock = clock.now
    durations = iter([0.045, 0.002] * 1000)  # the motherboard's Apply(): 45 ms in one frame, 2 ms in the next
    real_write = sim.write

    def write(device, colors):
        real_write(device, colors)
        clock.t += next(durations) if device.type == 0x00010000 else 0.003

    sim.write = write
    stats = AuraSession(sim, clock).run_effect(Look(effect=Effect.RAINBOW), 2.0)
    assert stats.frames > 20 and stats.longest_ms == pytest.approx(48.0)


def test_show_twice_in_a_row_waits_for_the_pace():
    from asus_aura.adapters.simulator import build

    clock = FakeClock()
    sim = build("1")
    sim._clock = clock.now
    aura = AuraSession(sim, clock)
    aura.show(VIOLET)
    aura.show(VIOLET)  # at once: waits rather than being refused
    assert clock.slept and clock.slept[0] == pytest.approx(0.054)


def test_an_interrupted_take_over_is_handed_back():
    sdk = FakeSdk(BOARD)
    real_acquire = sdk.acquire

    def acquire():
        real_acquire()
        raise KeyboardInterrupt

    sdk.acquire = acquire
    aura = AuraSession(sdk)
    with pytest.raises(KeyboardInterrupt):
        aura.devices()
    assert sdk.calls == ["acquire", "release"] and not aura.held


def test_a_failing_hand_back_after_a_failed_take_over_reports_the_first_error():
    from asus_aura.domain.errors import ControlFailed

    sdk = FakeSdk(BOARD)
    sdk.fail["devices"] = ControlFailed("Enumerate failed")
    sdk.fail["release"] = ControlFailed("busy")
    with pytest.raises(ControlFailed, match="Enumerate failed"):
        AuraSession(sdk).devices()


def test_abandon_ends_without_handing_back():
    sdk = FakeSdk(BOARD)
    aura = AuraSession(sdk)
    aura.abandon()  # nothing taken: nothing to drop
    aura.devices()
    aura.abandon()
    aura.release()
    assert sdk.calls == ["acquire", "devices", "abandon"] and not aura.held
