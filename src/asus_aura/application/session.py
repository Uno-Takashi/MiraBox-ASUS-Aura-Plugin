"""`AuraSession`: the Aura SDK used step by step, for the library and the command line.

The first call that needs control (`devices`, `show`, `run_effect`) takes it from Armoury Crate; `release` (or
leaving the `with` block) hands it back. Every SDK call still passes the adapter's write gate.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..domain.availability import Availability
from ..domain.devices import ALL, AuraDevice, resolve
from ..domain.effects import frame
from ..domain.errors import DeviceNotFound
from ..domain.gate import FRAME_INTERVAL
from ..domain.look import Look
from .ports import AuraSdk, Clock, SystemClock


@dataclass(frozen=True)
class EffectStats:
    """How an effect run went: frames written, and the time one frame's writes took."""

    frames: int
    seconds: float
    average_ms: float
    longest_ms: float

    @property
    def fps(self) -> float:
        return self.frames / self.seconds if self.seconds > 0 else 0.0


class AuraSession:
    def __init__(self, sdk: AuraSdk, clock: Clock | None = None):
        self.sdk = sdk
        self.clock = clock or SystemClock()
        self.held = False
        self._devices: list[AuraDevice] | None = None

    def __enter__(self) -> AuraSession:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()

    def availability(self) -> Availability:
        """Reads only: whether the SDK is registered and LightingService runs."""
        return self.sdk.availability()

    def acquire(self) -> None:
        """Take control (SwitchMode) and list the devices, once."""
        if not self.held:
            try:
                self.sdk.acquire()
            except Exception:
                self.sdk.release()  # SwitchMode may have half happened: hand back whatever was taken
                raise
            self.held = True
            self._devices = list(self.sdk.devices())

    def devices(self) -> list[AuraDevice]:
        """The devices of an allowed type (takes control: the SDK lists devices only to the program in control)."""
        self.acquire()
        return list(self._devices or [])

    def targets(self, target: str = ALL) -> list[AuraDevice]:
        """The devices `target` names ("" = all). Raises DeviceNotFound."""
        found = resolve(self.devices(), target)
        if not found:
            raise DeviceNotFound(f"device {target} is not there" if target else "the SDK listed no device")
        return found

    def show(self, look: Look, target: str = ALL, t: float = 0.0) -> list[AuraDevice]:
        """Write one frame of `look` to the devices `target` names; returns them."""
        devices = self.targets(target)
        for d in devices:
            self.sdk.write(d, frame(look, d.lights, t))
        return devices

    def run_effect(
        self,
        look: Look,
        seconds: float,
        target: str = ALL,
        on_frame: Callable[[int], None] | None = None,
    ) -> EffectStats:
        """Draw `look` frame by frame for `seconds` (one frame every gate.FRAME_INTERVAL) and measure the writes."""
        devices = self.targets(target)
        start = self.clock.now()
        frames, total, longest = 0, 0.0, 0.0
        while True:
            now = self.clock.now()
            if now - start >= seconds:
                break
            for d in devices:
                self.sdk.write(d, frame(look, d.lights, now - start))
            took = self.clock.now() - now
            frames += 1
            total += took
            longest = max(longest, took)
            if on_frame is not None:
                on_frame(frames)
            self.clock.sleep(max(FRAME_INTERVAL - took, 0.0))
        elapsed = self.clock.now() - start
        return EffectStats(frames, elapsed, total / frames * 1000 if frames else 0.0, longest * 1000)

    def release(self) -> None:
        """Hand the lights back to Armoury Crate (ReleaseControl), if this session took them."""
        if self.held:
            self.held = False
            self._devices = None
            self.sdk.release()
