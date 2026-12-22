"""The lighting engine: the one writer that every key and knob of the plugin shares.

Control. Nothing touches the lights until a user gesture asks for a change (`change`, `find_devices`). The first
one takes control from Armoury Crate (`AuraSdk.acquire`, then the device list); from then on the engine holds it
until `release` (the Release key), `close` (the plugin ends) or a failure (then it hands control back and shows the
error; the next gesture tries again). While the engine holds control, Armoury Crate's own effect is paused.

Writes. A change is shown at once (the view carries the new look, marked pending) and written by the worker, which
writes only the latest look of each device: a fast knob spin becomes one write. Writes are paced at
`gate.FRAME_INTERVAL` per device, an identical frame is never written twice, and the software effects (breathing,
colour cycle, rainbow) are drawn frame by frame while control is held.

Availability. While a key or knob is shown, the SDK's availability is read every `poll_interval` seconds (reads
only: the class registration and LightingService's state); an unavailable SDK refuses gestures at once.

Everything goes through the ports: the SDK, the task runner, the clock, the scheduler and the log.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from enum import StrEnum

from ..domain.availability import Availability
from ..domain.devices import ALL, AuraDevice
from ..domain.effects import frame
from ..domain.errors import ControlBusy, InvalidValue
from ..domain.gate import FRAME_INTERVAL, apply_verdict
from ..domain.look import DEFAULT_LOOK, Look
from .ports import AuraSdk, Clock, Log, NullLog, Scheduler, SystemClock, TaskRunner

AVAILABILITY_KEY = "asus-aura-availability"
PACE = FRAME_INTERVAL * 0.9  # writes of one device closer than this wait for the next round

ResultCallback = Callable[[bool], None]


class Control(StrEnum):
    RELEASED = "released"  # Armoury Crate shows its own lighting (also before the first gesture)
    HELD = "held"  # the plugin holds control
    FAILED = "failed"  # taking control or a write failed; control was handed back


@dataclass(frozen=True)
class EngineView:
    """Everything a key or knob needs to draw itself."""

    availability: Availability | None = None  # None before the first probe
    control: Control = Control.RELEASED
    devices: tuple[AuraDevice, ...] = ()
    listed: bool = False  # the devices were listed at least once
    looks: tuple[tuple[str, Look], ...] = ()  # per device id
    default: Look = DEFAULT_LOOK  # the look of the "all devices" target
    pending: frozenset[str] = frozenset()  # targets with a change not yet written ("" = all)
    error: str | None = None  # why control failed
    busy: bool = False  # it failed because another program of this plugin holds the lighting

    def look(self, target: str) -> Look:
        if target == ALL:
            return self.default
        return dict(self.looks).get(target, self.default)

    @property
    def available(self) -> bool:
        return self.availability is None or self.availability.ok

    def has_target(self, target: str) -> bool:
        """False when the devices were listed and the target names none of them."""
        return target == ALL or not self.listed or any(d.id == target for d in self.devices)

    def is_pending(self, target: str) -> bool:
        return target in self.pending or (target != ALL and ALL in self.pending)


@dataclass
class _Result:
    target: str
    callback: ResultCallback


def start_thread(job: Callable[[], None]) -> None:
    """The default task runner: a daemon thread per job."""
    threading.Thread(target=job, daemon=True).start()


@dataclass
class _Work:
    """What the worker has been asked to do (guarded by the engine's lock)."""

    acquire: bool = False
    release: bool = False
    refresh: bool = False  # list the devices again (the find button while control is held)
    dirty: set[str] = field(default_factory=set)  # devices whose look changed
    dirty_all: bool = False
    results: list[_Result] = field(default_factory=list)
    released: list[ResultCallback] = field(default_factory=list)
    finds: list[Callable[[EngineView], None]] = field(default_factory=list)


class LightingEngine:
    poll_interval = 10.0  # seconds between availability reads while something is shown

    def __init__(
        self,
        sdk: AuraSdk,
        run_in_background: TaskRunner = start_thread,
        clock: Clock | None = None,
        log: Log | None = None,
    ):
        self.sdk = sdk
        self._run = run_in_background
        self._clock = clock or SystemClock()
        self._log = log or NullLog()
        self._lock = threading.Lock()
        self._view = EngineView()
        self._work = _Work()
        self._running = False
        self._generation = 0  # counts changes asked for: a round that began before one does not clear `pending`
        self._frames: dict[str, tuple[int, ...]] = {}  # the last frame written per device
        self._applied: dict[str, float] = {}  # when each device was last applied
        self._started = 0.0  # when control was taken (the effects' time origin)
        self._subscribers: dict[str, Callable[[EngineView], None]] = {}
        self._scheduler: Scheduler | None = None
        self._probing = False
        self._publish_pending = False

    # --- reading -------------------------------------------------------------------------------------------
    def view(self) -> EngineView:
        with self._lock:
            return self._view

    def subscribe(self, key: str, callback: Callable[[EngineView], None], scheduler: Scheduler) -> None:
        """Get every new view; the first subscriber starts the availability polling on `scheduler`."""
        with self._lock:
            first = not self._subscribers
            self._subscribers[key] = callback
            view = self._view
        if first:
            self._scheduler = scheduler
            scheduler.set_interval(AVAILABILITY_KEY, self.poll_interval * 1000, self.refresh_availability)
        self._show(key, callback, view)
        if first or view.availability is None:
            self.refresh_availability()

    def unsubscribe(self, key: str) -> None:
        with self._lock:
            had = self._subscribers.pop(key, None) is not None
            scheduler = self._scheduler if had and not self._subscribers else None
            if scheduler is not None:
                self._scheduler = None
        if scheduler is not None:  # the last one left: stop polling
            scheduler.clear_interval(AVAILABILITY_KEY)

    def refresh_availability(self) -> None:
        """Read the availability in the background (reads only) and publish it when it changed."""
        with self._lock:
            if self._probing:
                return
            self._probing = True

        def job() -> None:
            try:
                availability = self.sdk.availability()
            except Exception as e:  # a probe that fails tells nothing: keep what was known
                self._log.warning(f"cannot read the Aura SDK's availability: {e!r}")
                availability = None
            finally:
                with self._lock:
                    self._probing = False
            if availability is not None:
                self._update(lambda v: replace(v, availability=availability))

        self._run(job)

    # --- gestures -------------------------------------------------------------------------------------------
    def change(self, target: str, change: Callable[[Look], Look], on_result: ResultCallback | None = None) -> bool:
        """Change the look of `target` ("" = every device) as a user gesture. Returns False when it cannot be done
        (the SDK is unavailable, the target names no listed device, or the change is invalid).

        The first change takes control from Armoury Crate. `on_result(ok)` runs once the change was written."""
        with self._lock:
            v = self._view
            if not v.available or not v.has_target(target):
                return False
            try:
                new = change(v.look(target))
            except InvalidValue:
                return False
            looks = dict(v.looks)
            default = v.default
            if target == ALL:
                default = new
                looks = {d.id: new for d in v.devices}
                self._work.dirty_all = True
            else:
                looks[target] = new
                self._work.dirty.add(target)
            if v.control != Control.HELD:
                self._work.acquire = True
            if on_result is not None:
                self._work.results.append(_Result(target, on_result))
            self._generation += 1
            self._view = replace(v, looks=tuple(looks.items()), default=default, pending=v.pending | {target})
            start = self._claim()
        if start:
            self._run(self._loop)
        self._publish_soon()  # not on the caller's thread: it is the WebSocket thread, and drawing takes time
        return True

    def find_devices(self, callback: Callable[[EngineView], None]) -> bool:
        """List the devices as a user gesture (it takes control, as listing needs it, and writes nothing; while
        control is held it lists them again, so new devices appear); `callback(view)` gets the view with the list,
        or with the error. Returns False when the SDK is unavailable."""
        with self._lock:
            if not self._view.available:
                return False
            if self._view.control != Control.HELD:
                self._work.acquire = True
            else:
                self._work.refresh = True
            self._work.finds.append(callback)
            start = self._claim()
        if start:
            self._run(self._loop)
        return True

    def release(self, on_result: ResultCallback | None = None) -> None:
        """Hand the lights back to Armoury Crate (`ReleaseControl`); changes not yet written are dropped.

        Always through the worker and the SDK, even when nothing seems held: an adapter may still owe a hand-back
        queued behind a call that timed out (a slow SwitchMode), and this waits for it."""
        with self._lock:
            self._work.release = True
            self._work.acquire = False
            if on_result is not None:
                self._work.released.append(on_result)
            start = self._claim()
        if start:
            self._run(self._loop)

    def close(self, timeout: float = 3.0) -> bool:
        """Hand control back before the process ends; True when it was handed back within `timeout`."""
        done = threading.Event()
        outcome: list[bool] = []
        self.release(lambda ok: (outcome.append(ok), done.set()))
        return done.wait(timeout) and outcome == [True]

    # --- the worker -----------------------------------------------------------------------------------------
    def _claim(self) -> bool:
        """Mark the worker running (call with the lock held); False when it already is."""
        if self._running:
            return False
        self._running = True
        return True

    def _has_work(self) -> bool:
        w, v = self._work, self._view
        held = v.control == Control.HELD
        animated = held and any(self._live(v, d.id) for d in v.devices)
        writes = held and (w.dirty_all or bool(w.dirty))  # without control, a change always asks to take it
        return w.acquire or w.release or w.refresh or writes or bool(w.finds) or animated

    def _live(self, view: EngineView, device_id: str) -> bool:
        """An effect the plugin shows on this device in this hold (written since control was taken). A stored look
        never starts animating by itself: not after a find, nor for a device a change did not name."""
        return view.look(device_id).animated and device_id in self._frames

    def _loop(self) -> None:
        try:
            while True:
                wait = self.step()
                if wait is None:
                    with self._lock:
                        if not self._has_work():
                            self._running = False
                            return
                    continue
                if wait > 0:
                    self._clock.sleep(wait)
        except Exception as e:  # never leave the engine marked running
            with self._lock:
                self._running = False
            self._log.error(f"the lighting engine stopped: {e!r}")

    def step(self) -> float | None:
        """One round of the worker. Returns how long to wait before the next round (None: nothing to do)."""
        with self._lock:
            release = self._work.release
        if release:
            self._release_now()
            return 0.0
        with self._lock:
            acquire = self._work.acquire and self._view.control != Control.HELD
        if acquire and not self._acquire_now():
            return 0.0
        with self._lock:
            refresh, self._work.refresh = self._work.refresh and self._view.control == Control.HELD, False
        if refresh and not self._list_again():
            return 0.0
        with self._lock:
            finds, self._work.finds = self._work.finds, []
            view = self._view
        for callback in finds:
            self._call(callback, view)
        return self._write_round()

    def _acquire_now(self) -> bool:
        try:
            self.sdk.acquire()
            devices = tuple(self.sdk.devices())
        except Exception as e:
            self._fail(f"taking control: {e}", busy=isinstance(e, ControlBusy))
            return False
        with self._lock:
            self._work.acquire = False  # only what a change asked for is written (nothing for a find)
            self._started = self._clock.now()
            v = self._view
            self._view = replace(v, control=Control.HELD, devices=devices, listed=True, error=None, busy=False)
        names = ", ".join(d.name for d in devices) or "none"
        self._log.info(f"took control of the Aura lighting; devices: {names}")
        self._publish()
        return True

    def _list_again(self) -> bool:
        try:
            devices = tuple(self.sdk.devices())
        except Exception as e:
            self._fail(f"listing the devices: {e}")
            return False
        self._update(lambda v: replace(v, devices=devices))
        return True

    def _write_round(self) -> float | None:
        with self._lock:
            v = self._view
            if self._work.release:
                return 0.0  # asked to hand back (also while control was being taken): write nothing more
            if v.control != Control.HELD:
                return None
            generation = self._generation
            dirty_all, dirty = self._work.dirty_all, set(self._work.dirty)
            self._work.dirty_all, self._work.dirty = False, set()
        retry: set[str] = set()
        try:
            for d in v.devices:
                look = v.look(d.id)
                if not (self._live(v, d.id) or dirty_all or d.id in dirty):
                    continue
                now = self._clock.now()  # per device: a slow Apply() of another device must not count as a pause
                colors = frame(look, d.lights, now - self._started)
                if colors == self._frames.get(d.id):
                    continue
                if apply_verdict(now, self._applied.get(d.id), PACE) is not None:
                    retry.add(d.id)  # written in the next round, with the look of that moment
                    continue
                self.sdk.write(d, colors)
                self._frames[d.id] = colors
                # From the end of the write: stricter than the adapters, which measure from the start of each write.
                self._applied[d.id] = self._clock.now()
        except Exception as e:
            self._fail(f"writing: {e}")
            return 0.0
        self._finish(generation, retry, v)
        animated = any(self._live(v, d.id) for d in v.devices)
        return FRAME_INTERVAL if animated or retry else None

    def _finish(self, generation: int, retry: set[str], view: EngineView) -> None:
        """Clear `pending` and report the results once everything asked for is written."""
        with self._lock:
            self._work.dirty |= retry
            if retry or generation != self._generation or not self._view.pending:
                return
            results, self._work.results = self._work.results, []
            self._view = replace(self._view, pending=frozenset())
        self._publish()
        for r in results:
            self._call(r.callback, view.has_target(r.target))

    def _release_now(self) -> None:
        # RELEASED before ReleaseControl runs: a gesture arriving meanwhile then asks to take control again
        with self._lock:
            held = self._view.control == Control.HELD
            self._work.release = self._work.refresh = False
            released, self._work.released = self._work.released, []
            dropped, self._work.results = self._work.results, []
            finds, self._work.finds = self._work.finds, []
            self._work.dirty, self._work.dirty_all = set(), False
            self._frames.clear()
            self._applied.clear()
            self._view = replace(self._view, control=Control.RELEASED, pending=frozenset(), error=None, busy=False)
        error = None
        try:
            self.sdk.release()  # also when not held: it waits for a hand-back the adapter still owes
            if held:
                self._log.info("handed the Aura lighting back to Armoury Crate")
        except Exception as e:
            error = f"releasing: {e}"
            self._log.error(error)
            self._update(lambda v: replace(v, error=error))
        self._publish()
        view = self.view()
        for callback in released:
            self._call(callback, error is None)
        for r in dropped:
            self._call(r.callback, False)
        for find in finds:
            self._call(find, view)

    def _fail(self, message: str, busy: bool = False) -> None:
        """Something failed: drop what was asked, show why, and hand control back (it may be held). FAILED is set
        before ReleaseControl runs, so a gesture arriving meanwhile asks to take control again."""
        self._log.error(message)
        with self._lock:
            self._work.acquire = self._work.refresh = False
            self._work.dirty, self._work.dirty_all = set(), False
            results, self._work.results = self._work.results, []
            finds, self._work.finds = self._work.finds, []
            self._frames.clear()
            self._applied.clear()
            self._view = replace(self._view, control=Control.FAILED, pending=frozenset(), error=message, busy=busy)
            view = self._view
        try:
            self.sdk.release()
        except Exception as e:
            self._log.error(f"releasing after the failure: {e}")
        self._publish()
        for r in results:
            self._call(r.callback, False)
        for find in finds:
            self._call(find, view)

    # --- publishing -----------------------------------------------------------------------------------------
    def _update(self, change: Callable[[EngineView], EngineView]) -> None:
        with self._lock:
            old = self._view
            self._view = change(old)
            changed = self._view != old
        if changed:
            self._publish()

    def _publish_soon(self) -> None:
        """Publish the latest view from the task runner; one job at a time, however many changes come."""
        with self._lock:
            if self._publish_pending:
                return
            self._publish_pending = True

        def job() -> None:
            with self._lock:
                self._publish_pending = False
            self._publish()

        self._run(job)

    def _publish(self) -> None:
        with self._lock:
            view, callbacks = self._view, list(self._subscribers.items())
        for key, callback in callbacks:
            self._show(key, callback, view)

    def _show(self, key: str, callback: Callable[[EngineView], None], view: EngineView) -> None:
        try:
            callback(view)
        except Exception as e:  # one key that cannot be drawn must not stop the others or the worker
            try:
                self._log.error(f"showing {key}: {e!r}")
            except Exception:
                pass

    def _call(self, callback: Callable, value: object) -> None:
        try:
            callback(value)
        except Exception as e:
            self._log.error(f"callback: {e!r}")
