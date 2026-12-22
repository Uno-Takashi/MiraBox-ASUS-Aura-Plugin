"""Summaries for menus and the command line."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..domain.devices import AuraDevice, describe, labels


@dataclass(frozen=True)
class DeviceSummary:
    """A device as a menu or a list shows it."""

    id: str
    name: str  # "AURA Mainboard (Motherboard, 8 LEDs)"
    label: str  # "MAINBOARD", "DRAM 2"
    type: int
    lights: int


def summaries(devices: Sequence[AuraDevice]) -> list[DeviceSummary]:
    short = labels(devices)
    return [DeviceSummary(d.id, describe(d), short[d.id], d.type, d.lights) for d in devices]
