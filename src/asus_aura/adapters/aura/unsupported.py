"""The `AuraSdk` port where there is no Aura SDK (everything but Windows)."""

from __future__ import annotations

from collections.abc import Sequence

from ...domain.availability import UNSUPPORTED, Availability
from ...domain.devices import AuraDevice
from ...domain.errors import NotSupported


class UnsupportedSdk:
    def __init__(self, platform: str):
        self.platform = platform

    def _refuse(self) -> NotSupported:
        return NotSupported(f"the Aura SDK exists only on Windows (this is {self.platform})")

    def availability(self) -> Availability:
        return UNSUPPORTED

    def acquire(self) -> None:
        raise self._refuse()

    def devices(self) -> list[AuraDevice]:
        raise self._refuse()

    def write(self, device: AuraDevice, colors: Sequence[int]) -> None:
        raise self._refuse()

    def release(self) -> None:
        pass  # nothing was taken

    def abandon(self) -> None:
        pass
