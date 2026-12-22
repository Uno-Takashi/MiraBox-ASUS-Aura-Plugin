"""Aura devices: the device types of the Aura SDK (the allow-list), the devices it lists, stable ids and targets.

The type codes are the ones ASUS documents for `IAuraSdk::Enumerate` (Aura SDK reference, IAuraSdk). The plugin
lists every device with `Enumerate(0)` and keeps only those whose type is in `DEVICE_TYPES`; a device of any other
type is never written to. A device's id is built from its type, its name and its number among devices with the same
type and name, so it stays the same across sessions while the hardware does.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

ALL_TYPES = 0x00000000  # Enumerate(0): every device

# type code -> (name, short label for the control bar)
DEVICE_TYPES: dict[int, tuple[str, str]] = {
    0x00010000: ("Motherboard", "MAINBOARD"),
    0x00011000: ("Motherboard LED strip", "LED STRIP"),
    0x00012000: ("All-in-one PC", "AIO PC"),
    0x00020000: ("Graphics card", "GPU"),
    0x00030000: ("Display", "DISPLAY"),
    0x00040000: ("Headset", "HEADSET"),
    0x00050000: ("Microphone", "MIC"),
    0x00060000: ("External HDD", "HDD"),
    0x00061000: ("External BD drive", "BD DRIVE"),
    0x00070000: ("DRAM", "DRAM"),
    0x00080000: ("Keyboard", "KEYBOARD"),
    0x00080001: ("Keyboard (5-zone)", "KEYBOARD"),
    0x00081000: ("Notebook keyboard", "KEYBOARD"),
    0x00081001: ("Notebook keyboard (4-zone)", "KEYBOARD"),
    0x00090000: ("Mouse", "MOUSE"),
    0x00091000: ("Mousepad", "MOUSEPAD"),
    0x000B0000: ("Chassis", "CHASSIS"),
    0x000C0000: ("Projector", "PROJECTOR"),
    0x000D1000: ("Water cooler", "COOLER"),
}

ALL = ""  # the target of every device


@dataclass(frozen=True)
class RawDevice:
    """A device as the SDK lists it (in its order)."""

    name: str
    type: int
    lights: int
    width: int = 0
    height: int = 0


@dataclass(frozen=True)
class AuraDevice:
    id: str  # stable across sessions: "<type>-<name>-<n>", for example "00010000-mainboard-1"
    index: int  # position in the SDK's list
    name: str  # as the SDK names it
    type: int
    lights: int  # number of LEDs
    width: int = 0
    height: int = 0

    @property
    def kind(self) -> str:
        return DEVICE_TYPES.get(self.type, ("Unknown", "DEVICE"))[0]

    @property
    def short(self) -> str:
        return DEVICE_TYPES.get(self.type, ("Unknown", "DEVICE"))[1]


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "device"


def type_allowed(device_type: int) -> bool:
    return device_type in DEVICE_TYPES


def identify(raws: Sequence[RawDevice]) -> tuple[list[AuraDevice], list[RawDevice]]:
    """The devices of an allowed type with their stable ids, and the ones left out (unknown types)."""
    seen: dict[tuple[int, str], int] = {}
    kept: list[AuraDevice] = []
    skipped: list[RawDevice] = []
    for index, raw in enumerate(raws):
        if not type_allowed(raw.type):
            skipped.append(raw)
            continue
        key = (raw.type, slug(raw.name))
        seen[key] = seen.get(key, 0) + 1
        device_id = f"{raw.type:08x}-{key[1]}-{seen[key]}"
        kept.append(AuraDevice(device_id, index, raw.name, raw.type, max(raw.lights, 0), raw.width, raw.height))
    return kept, skipped


def resolve(devices: Sequence[AuraDevice], target: str) -> list[AuraDevice]:
    """The devices a target setting names: "" = all of them, else the one with that id (or none)."""
    if target == ALL:
        return list(devices)
    return [d for d in devices if d.id == target]


def labels(devices: Sequence[AuraDevice]) -> dict[str, str]:
    """A short label per device id ("DRAM 1", "DRAM 2" when there are two)."""
    counts: dict[str, int] = {}
    for d in devices:
        counts[d.short] = counts.get(d.short, 0) + 1
    seen: dict[str, int] = {}
    out: dict[str, str] = {}
    for d in devices:
        seen[d.short] = seen.get(d.short, 0) + 1
        out[d.id] = f"{d.short} {seen[d.short]}" if counts[d.short] > 1 else d.short
    return out


def describe(device: AuraDevice) -> str:
    """ "AURA Mainboard (Motherboard, 8 LEDs)" for menus and the command line."""
    leds = "1 LED" if device.lights == 1 else f"{device.lights} LEDs"
    return f"{device.name} ({device.kind}, {leds})"
