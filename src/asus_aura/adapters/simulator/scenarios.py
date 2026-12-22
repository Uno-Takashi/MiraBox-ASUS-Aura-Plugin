"""Ready-made simulated desks, and the shared ones that ASUS_AURA_SIMULATOR selects.

- "1": a motherboard (8 LEDs) and an addressable LED strip on one of its headers (30 LEDs).
- "multi": the same, two DRAM modules (8 LEDs each) and a device of a type outside the allow-list (never written).
- "stopped": "1" while Armoury Crate's LightingService is not running (every gesture is refused).
- "missing": the Aura SDK is not installed.
- "refuse": SwitchMode fails (control cannot be taken).
- "busy": another program of this plugin holds the control lock (the plugin while a command runs, or the reverse).
- "real-status": the devices of "1" with the real availability probes of this system (reads only: the class
  registration and LightingService's state). scripts/exe_smoke.py uses it to check that a frozen build loads its
  Windows probes; nothing is created and no light changes.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from ...domain.availability import Availability, Service
from .sdk import SimulatedAuraSdk, SimulatedDevice

SCENARIOS = ("1", "multi", "stopped", "missing", "refuse", "busy", "real-status")


def _desk() -> list[SimulatedDevice]:
    return [
        SimulatedDevice("AURA Mainboard", 0x00010000, 8),
        SimulatedDevice("AURA Addressable Strip", 0x00011000, 30, width=30, height=1),
    ]


def build(scenario: str, availability: Callable[[], Availability] | None = None) -> SimulatedAuraSdk:
    """A fresh simulated SDK for `scenario` (`availability`: the real probe, for "real-status")."""
    if scenario == "multi":
        return SimulatedAuraSdk(
            *_desk(),
            SimulatedDevice("AURA DRAM", 0x00070000, 8),
            SimulatedDevice("AURA DRAM", 0x00070000, 8),
            SimulatedDevice("Future device", 0x00F00000, 4),
        )
    if scenario == "stopped":
        return SimulatedAuraSdk(*_desk(), service=Service.STOPPED)
    if scenario == "missing":
        return SimulatedAuraSdk(*_desk(), registered=False, service=Service.MISSING)
    if scenario == "refuse":
        return SimulatedAuraSdk(*_desk(), refuse_control=True)
    if scenario == "busy":
        return SimulatedAuraSdk(*_desk(), busy=True)
    if scenario == "real-status":
        return SimulatedAuraSdk(*_desk(), availability=availability)
    return SimulatedAuraSdk(*_desk())


_shared: dict[str, SimulatedAuraSdk] = {}
_lock = threading.Lock()


def shared(scenario: str = "1", availability: Callable[[], Availability] | None = None) -> SimulatedAuraSdk:
    """The simulated SDK of this process for a scenario (so a write is seen by the next read)."""
    with _lock:
        if scenario not in _shared:
            _shared[scenario] = build(scenario, availability)
        return _shared[scenario]
