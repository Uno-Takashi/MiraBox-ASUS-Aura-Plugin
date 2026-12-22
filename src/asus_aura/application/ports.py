"""The ports: what the application needs from the outside, as protocols the adapters implement."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Protocol

from ..domain.availability import Availability
from ..domain.devices import AuraDevice


class AuraSdk(Protocol):
    """ASUS's Aura SDK. Only `availability` is free; every other call goes through the write gate, and the first
    one that needs control (`acquire`) takes it from Armoury Crate until `release`."""

    def availability(self) -> Availability:
        """Whether the SDK is registered and LightingService runs (reads only, no SDK object is created)."""

    def acquire(self) -> None:
        """Create `aura.sdk.1` and call `SwitchMode()`: the lights follow this program until `release()`."""

    def devices(self) -> list[AuraDevice]:
        """`Enumerate(0)`: the devices of an allowed type, in the SDK's order (needs control)."""

    def write(self, device: AuraDevice, colors: Sequence[int]) -> None:
        """Set the colour of every LED of `device` (0x00BBGGRR values) and `Apply()` (needs control)."""

    def release(self) -> None:
        """`ReleaseControl(0)`: hand the lights back to Armoury Crate."""

    def abandon(self) -> None:
        """Drop the SDK object without ReleaseControl and end COM, as a program does that ends without handing back
        (ASUS: control is then released when the program shuts down properly). For the hardware test only."""


class Scheduler(Protocol):
    """Repeating callbacks (the plugin's timer)."""

    def set_interval(self, key: str, delay_ms: float, callback: Callable[[], None]) -> None: ...

    def clear_interval(self, key: str) -> None: ...


class Clock(Protocol):
    def now(self) -> float:
        """Seconds on a clock that only moves forward."""

    def sleep(self, seconds: float) -> None: ...


class SystemClock:
    """The real clock (time.monotonic)."""

    def now(self) -> float:
        return time.monotonic()

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)


class Log(Protocol):
    def info(self, message: str) -> None: ...

    def warning(self, message: str) -> None: ...

    def error(self, message: str) -> None: ...


class NullLog:
    """A Log that drops everything."""

    def info(self, message: str) -> None:
        pass

    def warning(self, message: str) -> None:
        pass

    def error(self, message: str) -> None:
        pass


TaskRunner = Callable[[Callable[[], None]], None]  # runs a job off the caller's thread (or right away, in tests)
DeviceList = Sequence[AuraDevice]
