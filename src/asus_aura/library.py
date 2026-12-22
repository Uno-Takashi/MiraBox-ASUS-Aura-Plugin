"""The library facade: `open_session()` and `availability()` wired to the real Aura SDK (or the simulator).

This is a composition root for library users and the command line: it picks the SDK (COM on Windows, "not
supported" elsewhere, or a simulated one when the ASUS_AURA_SIMULATOR environment variable names a scenario).
"""

from __future__ import annotations

import os
from collections.abc import Mapping

from .adapters.aura import system_probe, system_sdk
from .application.ports import AuraSdk
from .application.session import AuraSession
from .domain.availability import Availability

# A scenario of adapters.simulator.scenarios turns the simulator on. Unset, "", "0", "false", "no" or "off" mean the
# real SDK; anything else is refused (a typo must not silently reach the real lights).
SIMULATOR_ENV = "ASUS_AURA_SIMULATOR"
REAL = ("", "0", "false", "no", "off")


class SimulatorSetting(ValueError):
    """ASUS_AURA_SIMULATOR names no scenario and does not say "off"."""


def scenario(environ: Mapping[str, str] | None = None) -> str:
    """The simulator scenario asked for, or "" for the real SDK. Raises SimulatorSetting for anything else."""
    from .adapters.simulator import SCENARIOS

    value = (os.environ if environ is None else environ).get(SIMULATOR_ENV, "").strip().lower()
    if value in REAL:
        return ""
    if value not in SCENARIOS:
        raise SimulatorSetting(
            f"{SIMULATOR_ENV}={value!r} is neither a simulator scenario ({', '.join(SCENARIOS)}) nor off "
            f"({', '.join(REAL[1:])})"
        )
    return value


def default_sdk(environ: Mapping[str, str] | None = None, platform: str | None = None) -> AuraSdk:
    """The system's Aura SDK, or the shared simulated one when ASUS_AURA_SIMULATOR names a scenario
    ("real-status": simulated devices with this system's real, read-only availability probes)."""
    name = scenario(environ)
    if name:
        from .adapters.simulator import shared

        return shared(name, system_probe(platform) if name == "real-status" else None)
    return system_sdk(platform)


def open_session(sdk: AuraSdk | None = None) -> AuraSession:
    """A session on the Aura SDK. It takes control on the first call that needs it; use it in a `with` block (or
    call `release()`) so the lights go back to Armoury Crate."""
    return AuraSession(sdk or default_sdk())


def availability(sdk: AuraSdk | None = None) -> Availability:
    """Whether the Aura SDK can be used here (reads only; nothing is created and no light changes)."""
    return (sdk or default_sdk()).availability()
