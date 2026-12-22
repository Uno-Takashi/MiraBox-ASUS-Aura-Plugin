"""The exceptions of the ASUS Aura library. Every one is an `AuraError`."""

from __future__ import annotations


class AuraError(Exception):
    """Base class of every error this library raises."""


class NotSupported(AuraError):
    """Not available on this system: the Aura SDK exists only on Windows."""


class SdkUnavailable(AuraError):
    """The Aura SDK cannot be used: not installed (class `aura.sdk.1` not registered), Armoury Crate's LightingService
    is not running, or the SDK binding is missing."""


class ControlFailed(AuraError):
    """Taking control, listing the devices, writing or releasing failed (the SDK refused, or the call timed out)."""


class ControlBusy(ControlFailed):
    """Another program of this plugin holds the lighting (the Stream Dock plugin or another `asus-aura`): one at a
    time, so two never write over each other or hand back the other's control."""


class DeviceNotFound(AuraError):
    """The device a target names is not among the devices the SDK listed."""


class InvalidValue(AuraError, ValueError):
    """A value outside what is taken (checked before anything is changed)."""


class GateRefused(AuraError):
    """A call or a value the write gate refuses (`domain.gate`): never sent to the SDK."""
