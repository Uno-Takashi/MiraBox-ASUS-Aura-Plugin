"""The simulator adapter: simulated Aura devices behind the application's `AuraSdk` port, with the same write gate
and call order as the real SDK (control first). Used by the tests, the end-to-end runs of the binaries and
ASUS_AURA_SIMULATOR (see `scenarios`)."""

from .scenarios import SCENARIOS, build, shared
from .sdk import ARMOURY_CRATE_COLOR, SimulatedAuraSdk, SimulatedDevice

__all__ = ["ARMOURY_CRATE_COLOR", "SCENARIOS", "SimulatedAuraSdk", "SimulatedDevice", "build", "shared"]
