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

PACE = FRAME_INTERVAL * 0.9  # one device is written at most this often (every adapter refuses closer than 30 ms)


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
        self._applied: dict[str, float] = {}  # when each device's last write ended

    def __enter__(self) -> AuraSession:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()

    def availability(self) -> Availability:
        """Reads only: whether the SDK is registered and LightingService runs."""
        return self.sdk.availability()

    def acquire(self) -> None:
        """Take control (SwitchMode) and list the devices, once. Whatever interrupts it (an error, or Ctrl+C while
        the SDK is still taking control), what was taken is handed back."""
        if self.held:
            return
        self.held = True  # first: release() then hands back whatever the SDK took, however this call ends
        try:
            self.sdk.acquire()
            self._devices = list(self.sdk.devices())
        except BaseException:
            try:
                self.release()
            except Exception:
                pass  # the error that stopped the take-over is the one to report
            raise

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

    def _write(self, device: AuraDevice, colors: tuple[int, ...]) -> float:
        """Write one device, never sooner than PACE after its last write ended (a slow Apply() of another device
        does not count as a pause); returns how long the write itself took."""
        last = self._applied.get(device.id)
        if last is not None and (wait := PACE - (self.clock.now() - last)) > 0:
            self.clock.sleep(wait)
        began = self.clock.now()
        self.sdk.write(device, colors)
        self._applied[device.id] = ended = self.clock.now()
        return ended - began

    def show(self, look: Look, target: str = ALL, t: float = 0.0) -> list[AuraDevice]:
        """Write one frame of `look` to the devices `target` names; returns them."""
        devices = self.targets(target)
        for d in devices:
            self._write(d, frame(look, d.lights, t))
        return devices

    def run_effect(
        self,
        look: Look,
        seconds: float,
        target: str = ALL,
        on_frame: Callable[[int], None] | None = None,
    ) -> EffectStats:
        """Draw `look` frame by frame for `seconds` (one frame every gate.FRAME_INTERVAL, each device paced on its
        own) and measure the writes."""
        devices = self.targets(target)
        start = self.clock.now()
        frames, total, longest = 0, 0.0, 0.0
        while True:
            now = self.clock.now()
            if now - start >= seconds:
                break
            took = sum(self._write(d, frame(look, d.lights, now - start)) for d in devices)
            frames += 1
            total += took
            longest = max(longest, took)
            if on_frame is not None:
                on_frame(frames)
            self.clock.sleep(max(FRAME_INTERVAL - (self.clock.now() - now), 0.0))
        elapsed = self.clock.now() - start
        return EffectStats(frames, elapsed, total / frames * 1000 if frames else 0.0, longest * 1000)

    def abandon(self) -> None:
        """End without handing back: drop the SDK object without ReleaseControl (the hardware test's question of
        what ASUS's service does then)."""
        if self.held:
            self.held = False
            self._devices = None
            self.sdk.abandon()

    def release(self) -> None:
        """Hand the lights back to Armoury Crate (ReleaseControl), if this session took them."""
        if self.held:
            self.held = False
            self._devices = None
            self._applied = {}
            self.sdk.release()
