"""In-memory fakes of the application's ports: no COM, no simulator."""

from __future__ import annotations

from collections.abc import Callable

from asus_aura.domain.availability import Availability
from asus_aura.domain.devices import AuraDevice
from asus_aura.domain.errors import ControlFailed
from tests.factories import READY


class FakeSdk:
    """The AuraSdk port: devices, and a log of every call ("acquire", "devices", ("write", id, colors), "release")."""

    def __init__(self, *devices: AuraDevice, availability: Availability = READY):
        self.listed = list(devices)
        self.state = availability
        self.held = False
        self.calls: list = []
        self.fail: dict[str, Exception] = {}  # call name -> raised

    def _maybe_fail(self, name: str) -> None:
        if name in self.fail:
            raise self.fail[name]

    def availability(self) -> Availability:
        self._maybe_fail("availability")
        return self.state

    def acquire(self) -> None:
        self.calls.append("acquire")
        self._maybe_fail("acquire")
        self.held = True

    def devices(self) -> list[AuraDevice]:
        self.calls.append("devices")
        self._maybe_fail("devices")
        if not self.held:
            raise ControlFailed("not held")
        return list(self.listed)

    def write(self, device: AuraDevice, colors) -> None:
        self.calls.append(("write", device.id, tuple(colors)))
        self._maybe_fail("write")

    def abandon(self) -> None:
        self.calls.append("abandon")
        self.held = False

    def release(self) -> None:
        self.calls.append("release")
        self._maybe_fail("release")
        self.held = False

    def writes(self, device_id: str | None = None) -> list[tuple[int, ...]]:
        return [c[2] for c in self.calls if isinstance(c, tuple) and (device_id is None or c[1] == device_id)]


class ManualRunner:
    """A TaskRunner that keeps the jobs until the test runs them."""

    def __init__(self):
        self.jobs: list[Callable[[], None]] = []

    def __call__(self, job: Callable[[], None]) -> None:
        self.jobs.append(job)

    def run(self) -> None:
        while self.jobs:
            self.jobs.pop(0)()


def run_now(job: Callable[[], None]) -> None:
    """A TaskRunner that runs the job at once (its loop must end on its own)."""
    job()


class FakeClock:
    def __init__(self, start: float = 100.0):
        self.t = start
        self.slept: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.t += seconds


class FakeScheduler:
    def __init__(self):
        self.intervals: dict[str, tuple[float, Callable[[], None]]] = {}
        self.cleared: list[str] = []

    def set_interval(self, key: str, delay_ms: float, callback: Callable[[], None]) -> None:
        self.intervals[key] = (delay_ms, callback)

    def clear_interval(self, key: str) -> None:
        self.cleared.append(key)
        self.intervals.pop(key, None)


class ListLog:
    def __init__(self):
        self.lines: list[tuple[str, str]] = []

    def info(self, message: str) -> None:
        self.lines.append(("info", message))

    def warning(self, message: str) -> None:
        self.lines.append(("warning", message))

    def error(self, message: str) -> None:
        self.lines.append(("error", message))

    def text(self, level: str = "error") -> str:
        return "\n".join(m for lv, m in self.lines if lv == level)
