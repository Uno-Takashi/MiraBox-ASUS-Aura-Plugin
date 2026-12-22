"""The `AuraSdk` port as a dry run: says which SDK calls a command would make, and makes none.

Every call still passes the write gate (through a simulated SDK of the "1" desk, whose devices stand in for the
real ones, which only the real SDK can list, and only to a program in control). The availability shown is the real
one, from the read-only probes. Used by the command line's `--dry-run`, so the user sees the exact sequence before
the first hardware session.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TextIO

from ...domain import gate
from ...domain.availability import Availability
from ...domain.colors import from_aura_value
from ...domain.devices import AuraDevice, describe
from ..simulator.scenarios import build
from .lock import LOCK_NAME

PREFIX = "dry run: would"


class DryRunSdk:
    def __init__(self, probe: Callable[[], Availability], out: TextIO):
        self._probe = probe
        self._out = out
        self._sim = build("1")

    def _say(self, text: str) -> None:
        print(f"{PREFIX} {text}", file=self._out)

    def availability(self) -> Availability:
        return self._probe()

    def acquire(self) -> None:
        if self._sim.held:
            return
        self._sim.acquire()  # through the gate: create, SwitchMode
        busy = "refused while the Stream Dock plugin or another asus-aura holds the lighting"
        self._say(f"take the control lock {LOCK_NAME} ({busy})")
        self._say(f"create {gate.SDK_PROGID} {gate.SDK_CLSID} in process and ask for IAuraSdk2")
        self._say("call IAuraSdk2.SwitchMode(): the lights stop following Armoury Crate")

    def devices(self) -> list[AuraDevice]:
        devices = self._sim.devices()
        self._say("call IAuraSdk2.Enumerate(0) and read each device's Name, Type, Width, Height and Lights.Count")
        self._say("keep only the device types of the allow-list; these simulated devices stand in for the real ones:")
        for d in devices:
            print(f"    {d.id}  {describe(d)}", file=self._out)
        return devices

    def write(self, device: AuraDevice, colors: Sequence[int]) -> None:
        self._sim.write(device, colors)  # through the gate: type, colours, pacing
        shown = sorted({from_aura_value(c).hex for c in colors})
        sample = ", ".join(shown[:3]) + (f" and {len(shown) - 3} more" if len(shown) > 3 else "")
        self._say(f"set IAuraRgbLight.Color on {len(colors)} LEDs of {device.name} ({sample}), then Apply()")

    def abandon(self) -> None:
        if self._sim.created:
            self._sim.abandon()
            self._say("drop the SDK object and end COM without ReleaseControl (ASUS: control is released when the "
                      "program shuts down properly)")  # fmt: skip

    def release(self) -> None:
        if not self._sim.held:
            return
        self._sim.release()
        self._say("call IAuraSdk2.ReleaseControl(0): Armoury Crate shows its own lighting again; give back the lock")
