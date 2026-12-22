"""ASUS Aura lighting through ASUS's Aura SDK (Windows, with Armoury Crate's LightingService). Unofficial.

    from asus_aura import Look, availability, open_session, parse_hex, preset

    print(availability().reason or "ready")      # reads only
    with open_session() as aura:                # takes control on the first call that needs it
        for device in aura.devices():           # AuraDevice(id="00010000-aura-mainboard-1", lights=8, ...)
            print(device.id, device.name)
        aura.show(preset(parse_hex("#b44dff"), brightness=60))
    # leaving the block hands the lights back to Armoury Crate (ReleaseControl)

Layers (each imports only the ones before it): `domain` (colours, devices, looks, effects, the write gate; pure),
`application` (the session, the plugin's lighting engine, ports), `adapters` (aura, simulator, render, streamdock,
cli). This module and `library` wire them for library users; `main` wires the MiraBox Stream Dock plugin. See
docs/protocol.md.
"""

from ._version import VERSION as __version__
from .application.session import AuraSession, EffectStats
from .domain.availability import Availability, Service
from .domain.colors import Rgb, parse_hex
from .domain.devices import DEVICE_TYPES, AuraDevice
from .domain.errors import (
    AuraError,
    ControlFailed,
    DeviceNotFound,
    GateRefused,
    InvalidValue,
    NotSupported,
    SdkUnavailable,
)
from .domain.look import Effect, Look, Speed, preset
from .library import SIMULATOR_ENV, availability, open_session

__all__ = [
    "DEVICE_TYPES",
    "SIMULATOR_ENV",
    "AuraDevice",
    "AuraError",
    "AuraSession",
    "Availability",
    "ControlFailed",
    "DeviceNotFound",
    "Effect",
    "EffectStats",
    "GateRefused",
    "InvalidValue",
    "Look",
    "NotSupported",
    "Rgb",
    "SdkUnavailable",
    "Service",
    "Speed",
    "__version__",
    "availability",
    "open_session",
    "parse_hex",
    "preset",
]
