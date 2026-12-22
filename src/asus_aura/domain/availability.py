"""Whether the Aura SDK can be used here, found without touching the lights.

The probes only read: the registration of the COM class `aura.sdk.1` (the registry) and the state of Armoury
Crate's LightingService (the service control manager). They never create an SDK object.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Service(StrEnum):
    RUNNING = "running"
    STOPPED = "stopped"  # installed, not running (stopped, starting, stopping or paused)
    MISSING = "missing"  # not installed
    UNKNOWN = "unknown"  # could not be asked


SERVICE_NAME = "LightingService"


@dataclass(frozen=True)
class Availability:
    supported: bool = True  # False: not Windows
    registered: bool = False  # the class aura.sdk.1 is registered
    sdk_path: str = ""  # its in-process server (AuraSdk_x64.dll)
    sdk_version: str = ""  # that file's version, when it could be read
    service: Service = Service.UNKNOWN

    @property
    def ok(self) -> bool:
        """Worth trying: the SDK is registered and LightingService is not known to be down."""
        return self.supported and self.registered and self.service in (Service.RUNNING, Service.UNKNOWN)

    @property
    def reason(self) -> str:
        """Why it cannot be used ("" when it can)."""
        if not self.supported:
            return "the Aura SDK exists only on Windows"
        if not self.registered:
            return "the Aura SDK is not installed (class aura.sdk.1 is not registered; it comes with Armoury Crate)"
        if self.service == Service.MISSING:
            return "Armoury Crate's LightingService is not installed"
        if self.service == Service.STOPPED:
            return "Armoury Crate's LightingService is not running"
        return ""

    @property
    def caption(self) -> str:
        """A few capitals for a key or the control bar."""
        if not self.supported:
            return "WINDOWS ONLY"
        if not self.registered:
            return "NO AURA SDK"
        if self.service in (Service.MISSING, Service.STOPPED):
            return "SERVICE OFF"
        return ""


UNSUPPORTED = Availability(supported=False)
