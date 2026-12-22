"""The lighting engine: control only on a gesture, coalesced and paced writes, effects, hand-back, failures."""

from __future__ import annotations

import threading
from dataclasses import replace

import pytest

from asus_aura.application.engine import AVAILABILITY_KEY, Control, EngineView, LightingEngine, start_thread
from asus_aura.domain.availability import Availability, Service
from asus_aura.domain.effects import frame
from asus_aura.domain.errors import ControlFailed, InvalidValue
from asus_aura.domain.gate import FRAME_INTERVAL
from asus_aura.domain.look import DEFAULT_LOOK, Effect, Look, brighter, toggled
from tests.application.fakes import FakeClock, FakeScheduler, FakeSdk, ListLog, ManualRunner, run_now
from tests.factories import BOARD, READY, STRIP, VIOLET

RED = Look(hue=0, saturation=100)


def make(*devices, availability=READY, runner=None, clock=None):
    sdk = FakeSdk(*(devices or (BOARD, STRIP)), availability=availability)
    runner = runner or ManualRunner()
    log = ListLog()
    engine = LightingEngine(sdk, runner, clock or FakeClock(), log)
    return engine, sdk, runner, log


def results():
    got: list[bool] = []
    return got, got.append


# --- nothing happens without a gesture ---------------------------------------------------------------------


def test_subscribing_reads_the_availability_only():
    engine, sdk, runner, _ = make()
    scheduler, seen = FakeScheduler(), []
    engine.subscribe("a", seen.append, scheduler)
    runner.run()
    assert AVAILABILITY_KEY in scheduler.intervals and scheduler.intervals[AVAILABILITY_KEY][0] == 10_000
    assert seen[0] == EngineView() and seen[-1].availability == READY
    assert sdk.calls == []  # no SDK object, no control
    engine.subscribe("b", seen.append, scheduler)
    assert runner.jobs == []  # the availability is known: no second probe
    engine.unsubscribe("a")
    assert scheduler.cleared == []
    engine.unsubscribe("b")
    engine.unsubscribe("never")
    assert scheduler.cleared == [AVAILABILITY_KEY]


def test_availability_probes_do_not_overlap_and_a_failing_probe_keeps_what_was_known():
    engine, sdk, runner, log = make()
    engine.refresh_availability()
    engine.refresh_availability()  # one probe at a time
    assert len(runner.jobs) == 1
    runner.run()
    assert engine.view().availability == READY
    sdk.fail["availability"] = OSError("registry")
    engine.refresh_availability()
    runner.run()
    assert engine.view().availability == READY and "registry" in log.text("warning")


# --- gestures ----------------------------------------------------------------------------------------------


def test_the_first_change_takes_control_and_shows_the_look_on_every_device():
    engine, sdk, runner, log = make()
    got, done = results()
    assert engine.change("", lambda look: RED, done)
    v = engine.view()
    assert v.default == RED and v.pending == {""} and v.control == Control.RELEASED and v.is_pending(BOARD.id)
    runner.run()
    v = engine.view()
    assert v.control == Control.HELD and v.devices == (BOARD, STRIP) and v.listed and not v.pending
    assert sdk.calls == ["acquire", "devices", ("write", BOARD.id, frame(RED, 8)), ("write", STRIP.id, frame(RED, 30))]
    assert got == [True] and "took control" in log.text("info")


def test_changes_are_refused_when_they_cannot_be_done():
    stopped = Availability(registered=True, service=Service.STOPPED)
    engine, sdk, runner, _ = make(availability=stopped)
    engine.refresh_availability()
    runner.run()
    assert not engine.change("", toggled) and not engine.find_devices(lambda v: None)

    engine, sdk, runner, _ = make()
    assert engine.change("", toggled)
    runner.run()
    assert not engine.change("missing-id", toggled)  # listed, and not there

    def invalid(look):
        raise InvalidValue("no")

    assert not engine.change("", invalid)
    assert sdk.calls == ["acquire", "devices", ("write", BOARD.id, frame(Look(on=False), 8)),
                         ("write", STRIP.id, frame(Look(on=False), 30))]  # fmt: skip


def test_a_device_target_writes_that_device_only():
    engine, sdk, runner, _ = make()
    engine.change("", lambda look: RED)
    runner.run()
    sdk.calls.clear()
    got, done = results()
    engine.change(STRIP.id, lambda look: VIOLET, done)
    runner.run()
    assert sdk.calls == [("write", STRIP.id, frame(VIOLET, 30))] and got == [True]
    v = engine.view()
    assert v.look(STRIP.id) == VIOLET and v.look(BOARD.id) == RED and v.look("") == RED
    engine.change("", lambda look: DEFAULT_LOOK)  # "all" sets every device again
    runner.run()
    assert engine.view().look(STRIP.id) == DEFAULT_LOOK


def test_a_device_target_before_listing_is_checked_after():
    engine, sdk, runner, _ = make()
    got, done = results()
    assert engine.change("00070000-gone-1", lambda look: RED, done)  # not listed yet: accepted
    runner.run()
    assert got == [False]  # the device was not there
    assert engine.view().has_target("") and not engine.view().has_target("00070000-gone-1")


def test_a_fast_spin_becomes_one_write_of_the_last_value():
    engine, sdk, runner, _ = make(BOARD)
    for _ in range(5):
        engine.change("", lambda look: brighter(look, -1, 5))
    runner.run()
    assert sdk.writes() == [frame(replace(DEFAULT_LOOK, brightness=75), 8)]


def test_an_identical_frame_is_not_written_again():
    engine, sdk, runner, _ = make(BOARD)
    engine.change("", lambda look: RED)
    runner.run()
    got, done = results()
    engine.change("", lambda look: RED, done)
    runner.run()
    assert len(sdk.writes()) == 1 and got == [True]


def test_writes_are_paced_and_the_latest_look_is_written_next_round():
    clock = FakeClock()
    engine, sdk, runner, _ = make(BOARD, clock=clock)
    engine.change("", lambda look: RED)
    runner.run()
    clock.t += 0.01
    got, done = results()
    engine.change("", lambda look: VIOLET, done)
    assert engine.step() == FRAME_INTERVAL  # too soon: kept for the next round
    assert len(sdk.writes()) == 1 and engine.view().pending and got == []
    clock.t += FRAME_INTERVAL
    assert engine.step() is None
    assert sdk.writes()[-1] == frame(VIOLET, 8) and not engine.view().pending and got == [True]


def test_effects_are_drawn_frame_by_frame_while_held():
    clock = FakeClock()
    engine, sdk, runner, _ = make(BOARD, clock=clock)
    engine.change("", lambda look: Look(effect=Effect.RAINBOW))
    assert engine.step() == FRAME_INTERVAL
    clock.t += FRAME_INTERVAL
    assert engine.step() == FRAME_INTERVAL
    first, second = sdk.writes()
    assert first == frame(Look(effect=Effect.RAINBOW), 8, 0) and second != first
    engine.change("", toggled)  # off: the animation stops after the black frame
    clock.t += FRAME_INTERVAL
    assert engine.step() is None and sdk.writes()[-1] == (0,) * 8


def test_a_change_during_a_round_keeps_pending_until_written():
    clock = FakeClock()
    engine, sdk, runner, _ = make(BOARD, clock=clock)
    got, done = results()
    engine.change("", lambda look: RED, done)
    real_write = sdk.write

    def write_then_change(device, colors):
        real_write(device, colors)
        if len(sdk.writes()) == 1:
            engine.change("", lambda look: VIOLET)  # arrives while the first write is under way

    sdk.write = write_then_change
    engine.step()
    assert engine.view().pending and got == []
    clock.t += FRAME_INTERVAL
    engine.step()
    assert not engine.view().pending and got == [True] and sdk.writes()[-1] == frame(VIOLET, 8)


# --- finding devices ---------------------------------------------------------------------------------------


def test_finding_devices_takes_control_once():
    engine, sdk, runner, _ = make()
    views = []
    assert engine.find_devices(views.append)
    runner.run()
    assert views[0].devices == (BOARD, STRIP) and views[0].control == Control.HELD
    assert engine.find_devices(views.append)
    runner.run()
    assert len(views) == 2 and sdk.calls.count("acquire") == 1


# --- handing back ------------------------------------------------------------------------------------------


def test_release_hands_control_back_and_drops_what_was_not_written():
    engine, sdk, runner, log = make()
    engine.change("", lambda look: RED)
    runner.run()
    got, done = results()
    dropped, lost = results()
    views = []
    engine.change("", lambda look: VIOLET, lost)
    engine.find_devices(views.append)
    engine.release(done)
    runner.run()
    v = engine.view()
    assert v.control == Control.RELEASED and not v.pending and sdk.calls[-1] == "release"
    assert got == [True] and dropped == [False] and views and "handed the Aura lighting back" in log.text("info")


def test_release_when_nothing_seems_held_still_asks_the_sdk():
    """An adapter may still owe a hand-back queued behind a call that timed out: release() waits for it."""
    engine, sdk, runner, _ = make()
    got, done = results()
    engine.release(done)
    engine.release()
    runner.run()
    assert got == [True] and sdk.calls == ["release"] and engine.view().control == Control.RELEASED


def test_a_failing_release_is_reported():
    engine, sdk, runner, log = make()
    engine.change("", lambda look: RED)
    runner.run()
    sdk.fail["release"] = ControlFailed("busy")
    got, done = results()
    engine.release(done)
    runner.run()
    assert got == [False] and engine.view().control == Control.RELEASED and "busy" in engine.view().error


def test_close_waits_for_the_hand_back():
    engine, sdk, _, _ = make(runner=run_now)
    engine.change("", lambda look: RED)
    assert engine.view().control == Control.HELD
    assert engine.close(timeout=1) and sdk.calls[-1] == "release"
    assert engine.close(timeout=1)  # nothing held any more


def test_close_gives_up_after_the_timeout():
    engine, sdk, runner, _ = make()
    engine.change("", lambda look: RED)
    runner.run()
    assert not engine.close(timeout=0.01)  # the worker never ran
    runner.run()
    assert sdk.calls[-1] == "release"


# --- failures ----------------------------------------------------------------------------------------------


def test_when_taking_control_fails_the_gesture_fails_and_the_next_one_tries_again():
    engine, sdk, runner, log = make()
    sdk.fail["acquire"] = ControlFailed("SwitchMode refused")
    got, done = results()
    views = []
    engine.change("", lambda look: RED, done)
    engine.find_devices(views.append)
    runner.run()
    v = engine.view()
    assert v.control == Control.FAILED and "SwitchMode refused" in v.error and got == [False] and views == [v]
    assert sdk.calls == ["acquire", "release"]  # handed back, in case it was taken
    del sdk.fail["acquire"]
    engine.change("", lambda look: RED, done)
    runner.run()
    assert engine.view().control == Control.HELD and got == [False, True] and engine.view().error is None


def test_a_failing_write_hands_control_back():
    engine, sdk, runner, log = make()
    engine.change("", lambda look: RED)
    runner.run()
    sdk.fail["write"] = ControlFailed("Apply failed")
    sdk.fail["release"] = ControlFailed("also")
    got, done = results()
    engine.change("", lambda look: VIOLET, done)
    runner.run()
    assert engine.view().control == Control.FAILED and got == [False]
    assert "Apply failed" in log.text() and "also" in log.text()


def test_the_worker_never_stays_marked_running_after_an_unexpected_error():
    engine, sdk, runner, log = make()
    engine.change("", lambda look: RED)
    engine.step = lambda: (_ for _ in ()).throw(RuntimeError("bug"))
    runner.run()
    assert "bug" in log.text()
    assert engine.change("", toggled) and runner.jobs  # a new worker was started


def test_a_subscriber_or_a_callback_that_raises_does_not_stop_the_others():
    engine, sdk, runner, log = make()
    seen = []

    def broken(view):
        raise ValueError("cannot draw")

    engine.subscribe("bad", broken, FakeScheduler())
    engine.subscribe("good", seen.append, FakeScheduler())
    engine.change("", lambda look: RED, lambda ok: (_ for _ in ()).throw(ValueError("callback")))
    runner.run()
    assert seen[-1].control == Control.HELD and "cannot draw" in log.text() and "callback" in log.text()
    log.error = lambda message: (_ for _ in ()).throw(OSError("log"))
    engine.change("", lambda look: VIOLET)  # a failing log is swallowed too
    runner.run()


def test_the_view_helpers():
    v = EngineView(looks=(("x", RED),), default=VIOLET, pending=frozenset({"x"}))
    assert v.look("x") == RED and v.look("y") == VIOLET and v.look("") == VIOLET
    assert v.available and v.has_target("anything") and v.is_pending("x") and not v.is_pending("")


def test_with_real_threads():
    engine = LightingEngine(FakeSdk(BOARD), start_thread)
    done = threading.Event()
    assert engine.change("", lambda look: RED, lambda ok: done.set())
    assert done.wait(5)
    assert engine.close(timeout=5) and engine.view().control == Control.RELEASED


@pytest.mark.parametrize("effect", [Effect.BREATHING, Effect.CYCLE])
def test_the_loop_animates_until_released(effect):
    clock = FakeClock()
    engine, sdk, runner, _ = make(BOARD, clock=clock)
    engine.change("", lambda look: Look(effect=effect))
    original_sleep = clock.sleep

    def sleep_then_release(seconds):
        original_sleep(seconds)
        if len(clock.slept) == 3:
            engine.release()

    clock.sleep = sleep_then_release
    runner.run()
    assert len(sdk.writes()) >= 2 and sdk.calls[-1] == "release" and clock.slept[0] == FRAME_INTERVAL


def test_a_release_before_control_was_taken_takes_nothing():
    engine, sdk, runner, _ = make()
    got, done = results()
    engine.change("", lambda look: RED, done)
    engine.release()
    runner.run()
    assert sdk.calls == ["release"] and got == [False] and engine.view().control == Control.RELEASED


def test_an_unchanged_availability_is_not_published_again():
    engine, sdk, runner, _ = make()
    seen = []
    engine.subscribe("a", seen.append, FakeScheduler())
    runner.run()
    count = len(seen)
    engine.refresh_availability()
    runner.run()
    assert len(seen) == count


def test_the_loop_looks_again_when_work_arrived_after_an_idle_round():
    engine, sdk, runner, _ = make(BOARD)
    engine.change("", lambda look: RED)
    real_step, rounds = engine.step, []

    def step():
        rounds.append(1)
        return None if len(rounds) == 1 else real_step()  # the first round saw nothing, yet work is waiting

    engine.step = step
    runner.run()
    assert len(rounds) >= 2 and sdk.writes() == [frame(RED, 8)]


def test_the_ports_defaults():
    from asus_aura.application.ports import NullLog, SystemClock

    log = NullLog()
    log.info("x")
    log.warning("x")
    log.error("x")
    clock = SystemClock()
    before = clock.now()
    clock.sleep(0)
    assert clock.now() >= before


# --- found by the independent review -------------------------------------------------------------------------


def test_a_change_while_release_control_runs_takes_control_again_and_does_not_spin():
    engine, sdk, runner, _ = make(BOARD)
    engine.change("", lambda look: RED)
    runner.run()
    got, done = results()
    real_release = sdk.release

    def release_with_a_turn_meanwhile():
        engine.change("", lambda look: VIOLET, done)  # the user turns a knob while ReleaseControl runs
        real_release()

    sdk.release = release_with_a_turn_meanwhile
    engine.release()
    rounds = []
    real_step = engine.step

    def counted():
        rounds.append(1)
        assert len(rounds) < 50, "the worker spins"
        return real_step()

    engine.step = counted
    runner.run()
    assert got == [True] and engine.view().control == Control.HELD and sdk.calls.count("acquire") == 2
    assert sdk.writes()[-1] == frame(VIOLET, 8)


def test_a_change_while_a_failure_hands_back_tries_again():
    engine, sdk, runner, _ = make(BOARD)
    engine.change("", lambda look: RED)
    runner.run()
    sdk.fail["write"] = ControlFailed("Apply failed")
    got, done = results()

    def release_with_a_turn_meanwhile():
        del sdk.fail["write"]
        engine.change("", lambda look: VIOLET, done)
        sdk.held = False

    sdk.release = release_with_a_turn_meanwhile
    engine.change("", lambda look: brighter(look, -1, 5))
    runner.run()
    assert got == [True] and engine.view().control == Control.HELD


def test_release_asked_while_control_is_being_taken_writes_nothing():
    engine, sdk, runner, _ = make()
    real_acquire = sdk.acquire

    def acquire_then_release_pressed():
        real_acquire()
        engine.release()

    sdk.acquire = acquire_then_release_pressed
    engine.change("", lambda look: RED)
    runner.run()
    assert sdk.calls == ["acquire", "devices", "release"] and engine.view().control == Control.RELEASED


def test_pacing_is_measured_per_device_from_the_end_of_its_write():
    clock = FakeClock()
    engine, sdk, runner, _ = make(BOARD, STRIP, clock=clock)
    real_write = sdk.write

    def slow_board(device, colors):
        real_write(device, colors)
        clock.t += 0.045 if device.id == BOARD.id else 0.012  # Apply() is slow I/O

    sdk.write = slow_board
    engine.change("", lambda look: RED)
    runner.run()
    written = {c[1]: i for i, c in enumerate(sdk.calls) if isinstance(c, tuple)}
    assert set(written) == {BOARD.id, STRIP.id}
    strip_done = clock.t
    engine.change(STRIP.id, lambda look: VIOLET)  # at once: too soon for the strip, written a round later
    assert engine.step() == FRAME_INTERVAL and sdk.writes(STRIP.id) == [frame(RED, 30)]
    clock.t = strip_done + FRAME_INTERVAL
    engine.step()
    assert sdk.writes(STRIP.id)[-1] == frame(VIOLET, 30)


def test_the_caller_thread_does_not_draw():
    engine, sdk, runner, _ = make(BOARD)
    seen = []
    engine.subscribe("a", seen.append, FakeScheduler())
    runner.run()
    count = len(seen)
    for _ in range(3):
        engine.change("", lambda look: brighter(look, -1, 5))
    assert len(seen) == count  # nothing drawn on the caller's (WebSocket) thread
    publishes = [job for job in runner.jobs if job.__name__ == "job"]
    assert len(publishes) == 1  # one publish job for the burst
    runner.run()
    assert seen[-1].default.brightness == 85


def test_busy_when_another_program_of_the_plugin_holds_the_lighting():
    from asus_aura.domain.errors import ControlBusy

    engine, sdk, runner, _ = make()
    sdk.fail["acquire"] = ControlBusy("held by asus-aura")
    got, done = results()
    engine.change("", lambda look: RED, done)
    runner.run()
    v = engine.view()
    assert v.control == Control.FAILED and v.busy and got == [False]
    del sdk.fail["acquire"]
    engine.change("", lambda look: RED)
    runner.run()
    assert engine.view().control == Control.HELD and not engine.view().busy


def test_finding_devices_writes_nothing_and_finds_new_ones_while_held():
    engine, sdk, runner, _ = make(BOARD)
    views = []
    engine.find_devices(views.append)
    runner.run()
    assert sdk.calls == ["acquire", "devices"] and views[-1].devices == (BOARD,)  # control taken, nothing written
    sdk.listed.append(STRIP)  # a device plugged in later
    engine.find_devices(views.append)
    runner.run()
    assert sdk.calls == ["acquire", "devices", "devices"] and views[-1].devices == (BOARD, STRIP)


def test_listing_again_can_fail():
    engine, sdk, runner, _ = make(BOARD)
    engine.find_devices(lambda v: None)
    runner.run()
    sdk.fail["devices"] = ControlFailed("Enumerate failed")
    views = []
    engine.find_devices(views.append)
    runner.run()
    assert views[-1].control == Control.FAILED and "Enumerate failed" in views[-1].error


def test_a_first_change_for_one_device_leaves_the_others_alone():
    engine, sdk, runner, _ = make()
    engine.change(BOARD.id, lambda look: RED)  # before listing: the target is checked after
    runner.run()
    assert sdk.writes() == [frame(RED, 8)] and sdk.writes(STRIP.id) == []


def test_close_after_a_failure_still_hands_back_and_reports_how_it_went():
    engine, sdk, runner, _ = make(runner=run_now)
    sdk.fail["acquire"] = ControlFailed("SwitchMode timed out")
    engine.change("", lambda look: RED)
    assert engine.view().control == Control.FAILED
    sdk.calls.clear()
    assert engine.close(timeout=1) and sdk.calls == ["release"]  # asked again, although nothing seems held
    sdk.fail["release"] = ControlFailed("still stuck")
    assert not engine.close(timeout=1)


def test_a_stored_effect_never_restarts_by_itself_after_a_release():
    """Rainbow on every device, Back to Armoury Crate, then the find button: the find takes control and writes
    nothing; the effect does not come back until a gesture asks for it."""
    clock = FakeClock()
    engine, sdk, runner, _ = make(clock=clock)
    engine.change("", lambda look: Look(effect=Effect.RAINBOW))
    engine.step()
    engine.release()
    engine.step()
    sdk.calls.clear()
    engine.find_devices(lambda view: None)
    assert engine.step() is None  # nothing to animate: no 60 ms rounds
    assert sdk.calls == ["acquire", "devices"]
    with engine._lock:
        assert not engine._has_work()


def test_a_change_for_one_device_does_not_animate_another_devices_stored_effect():
    clock = FakeClock()
    engine, sdk, runner, _ = make(clock=clock)
    engine.change(STRIP.id, lambda look: Look(effect=Effect.BREATHING))  # the strip's own look: breathing
    engine.step()
    engine.release()
    engine.step()
    sdk.calls.clear()
    engine.change(BOARD.id, lambda look: RED)  # a later hold, for the motherboard only
    assert engine.step() is None
    assert [c[1] for c in sdk.calls if isinstance(c, tuple)] == [BOARD.id]
    clock.t += FRAME_INTERVAL
    engine.change(STRIP.id, lambda look: look)  # once a gesture names the strip, its effect runs again
    assert engine.step() == FRAME_INTERVAL and sdk.writes(STRIP.id)
