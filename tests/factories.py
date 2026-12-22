"""Small builders shared by the tests of every layer."""

from __future__ import annotations

from dataclasses import replace

from asus_aura.application.engine import Control, EngineView
from asus_aura.domain.availability import Availability, Service
from asus_aura.domain.devices import AuraDevice
from asus_aura.domain.look import Look

READY = Availability(registered=True, sdk_path=r"C:\AuraSdk_x64.dll", sdk_version="3.8.1.0", service=Service.RUNNING)
BOARD = AuraDevice("00010000-aura-mainboard-1", 0, "AURA Mainboard", 0x00010000, 8)
STRIP = AuraDevice("00011000-aura-addressable-strip-1", 1, "AURA Addressable Strip", 0x00011000, 30, 30, 1)
DRAM1 = AuraDevice("00070000-aura-dram-1", 2, "AURA DRAM", 0x00070000, 8)
DRAM2 = AuraDevice("00070000-aura-dram-2", 3, "AURA DRAM", 0x00070000, 8)
VIOLET = Look(hue=275, saturation=70, brightness=80)


def held(look: Look = VIOLET, devices=(BOARD, STRIP), **changes) -> EngineView:
    """A view while the plugin holds control."""
    return replace(EngineView(READY, Control.HELD, tuple(devices), True, (), look), **changes)
