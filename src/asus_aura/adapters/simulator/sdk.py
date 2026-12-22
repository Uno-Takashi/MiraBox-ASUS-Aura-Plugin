"""A simulated Aura SDK: devices with LEDs, control taken and handed back, every call through the write gate.

It behaves like ASUS documents the real one: nothing can be listed or written before `SwitchMode` (control), a
write sets every LED and `Apply()` shows it, and `ReleaseControl` hands the lights back to Armoury Crate, which
shows its own profile again (`ARMOURY_CRATE_COLOR` here). `calls` records each call in order, as the gate names it.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from ...domain import gate
from ...domain.availability import Availability, Service
from ...domain.devices import ALL_TYPES, AuraDevice, RawDevice, identify
from ...domain.errors import ControlBusy, ControlFailed, SdkUnavailable

ARMOURY_CRATE_COLOR = 0x00FF8000  # what the simulated Armoury Crate profile shows (0x00BBGGRR: an azure blue)
SDK_PATH = r"C:\Program Files\ASUS\AuraSDK\AuraSdk_x64.dll"


@dataclass
class SimulatedDevice:
    name: str
    type: int
    lights: int
    width: int = 0
    height: int = 0
    colors: list[int] = field(default_factory=list)  # what the LEDs show
    applies: int = 0
    last_apply: float | None = None

    def __post_init__(self) -> None:
        if not self.colors:
            self.colors = [ARMOURY_CRATE_COLOR] * self.lights


class SimulatedAuraSdk:
    def __init__(
        self,
        *devices: SimulatedDevice,
        registered: bool = True,
        service: Service = Service.RUNNING,
        refuse_control: bool = False,
        fail_writes: bool = False,
        busy: bool = False,
        clock: Callable[[], float] = time.monotonic,
        availability: Callable[[], Availability] | None = None,
    ):
        self.sim_devices = list(devices)
        self.registered = registered
        self.service = service
        self.refuse_control = refuse_control
        self.fail_writes = fail_writes
        self.busy = busy  # another program of this plugin holds the control lock
        self._clock = clock
        self._availability = availability
        self.held = False  # SwitchMode succeeded
        self.created = False  # aura.sdk.1 created (ReleaseControl is sent whenever it is)
        self.calls: list[str] = []
        self.color_puts = 0
        self.abandoned = False  # dropped without ReleaseControl
        self._handles: dict[str, SimulatedDevice] = {}

    def _gate(self, call: str) -> None:
        gate.require(gate.call_verdict(call))
        self.calls.append(call)

    def availability(self) -> Availability:
        if self._availability is not None:
            return self._availability()
        return Availability(
            registered=self.registered,
            sdk_path=SDK_PATH if self.registered else "",
            sdk_version="3.08.01.0" if self.registered else "",
            service=self.service,
        )

    def acquire(self) -> None:
        if self.held:
            return
        a = self.availability()
        if not a.ok:
            raise SdkUnavailable(a.reason)
        if self.busy:
            raise ControlBusy("the lighting is held by another program of this plugin (simulated)")
        self._gate(gate.CREATE)
        self.created = True
        self._gate(gate.SWITCH_MODE)
        if self.refuse_control:
            raise ControlFailed("SwitchMode failed (simulated)")
        self.held = True

    def devices(self) -> list[AuraDevice]:
        gate.require(gate.control_verdict(self.held, gate.ENUMERATE))
        gate.require(gate.enumerate_verdict(ALL_TYPES))
        self._gate(gate.ENUMERATE)
        self._gate("IAuraSyncDeviceCollection.Count")
        raws = []
        for d in self.sim_devices:
            for read in ("Item", "Name", "Type", "Width", "Height", "Lights"):
                self._gate(f"IAuraSyncDeviceCollection.{read}" if read == "Item" else f"IAuraSyncDevice.{read}")
            self._gate("IAuraRgbLightCollection.Count")
            raws.append(RawDevice(d.name, d.type, d.lights, d.width, d.height))
        kept, _ = identify(raws)
        self._handles = {k.id: self.sim_devices[k.index] for k in kept}
        return kept

    def write(self, device: AuraDevice, colors: Sequence[int]) -> None:
        gate.require(gate.control_verdict(self.held, gate.SET_COLOR))
        sim = self._handles.get(device.id)
        if sim is None:
            raise ControlFailed(f"device {device.id} was not listed")
        gate.require(gate.frame_verdict(sim.type, sim.lights, colors))
        now = self._clock()
        gate.require(gate.apply_verdict(now, sim.last_apply))
        if self.fail_writes:
            raise ControlFailed("Apply failed (simulated)")
        self._gate("IAuraRgbLightCollection.Item")
        self._gate(gate.SET_COLOR)
        self.color_puts += len(colors)
        self._gate(gate.APPLY)
        sim.colors = list(colors)
        sim.applies += 1
        sim.last_apply = now

    def abandon(self) -> None:
        """Dropped without ReleaseControl: the LEDs keep what they show (what ASUS's service then does is what the
        hardware test finds out)."""
        self.held = self.created = False
        self._handles = {}
        self.abandoned = True

    def release(self) -> None:
        if not self.created:
            return
        gate.require(gate.release_verdict(0))
        self._gate(gate.RELEASE_CONTROL)
        self.held = self.created = False
        self._handles = {}
        for d in self.sim_devices:  # Armoury Crate shows its profile again
            d.colors = [ARMOURY_CRATE_COLOR] * d.lights
            d.last_apply = None
