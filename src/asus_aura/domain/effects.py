"""The software effects as frames: the colour of every LED of a device at a moment.

The Aura SDK sets colours only, so the plugin animates breathing, colour cycle and rainbow itself, one frame at a
time (ASUS suggests updating about every 60 ms). `frame` is a pure function of the look, the number of LEDs and the
time since the effect started; it returns the SDK's colour values (0x00BBGGRR).
"""

from __future__ import annotations

import math

from .colors import Rgb, aura_value, hsv
from .look import Effect, Look, Speed

# seconds per round
PERIODS: dict[Effect, dict[Speed, float]] = {
    Effect.BREATHING: {Speed.SLOW: 6.0, Speed.NORMAL: 4.0, Speed.FAST: 2.0},
    Effect.CYCLE: {Speed.SLOW: 30.0, Speed.NORMAL: 12.0, Speed.FAST: 5.0},
    Effect.RAINBOW: {Speed.SLOW: 10.0, Speed.NORMAL: 5.0, Speed.FAST: 2.5},
}
BREATHING_FLOOR = 0.1  # the dimmest point of a breath, as a share of the brightness


def breath(t: float, period: float) -> float:
    """0..1..0 over one period, smoothly (raised cosine), starting dark."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * (t % period) / period)


def pixel(look: Look, index: int, lights: int, t: float) -> Rgb:
    """The colour of LED `index` of `lights` at `t` seconds."""
    if not look.on:
        return Rgb(0, 0, 0)
    if look.effect == Effect.BREATHING:
        level = look.brightness * (
            BREATHING_FLOOR + (1 - BREATHING_FLOOR) * breath(t, PERIODS[look.effect][look.speed])
        )
        return hsv(look.hue, look.saturation, level)
    if look.effect == Effect.CYCLE:
        hue = look.hue + 360 * t / PERIODS[look.effect][look.speed]
        return hsv(hue, look.saturation or 100, look.brightness)
    if look.effect == Effect.RAINBOW:
        hue = look.hue + 360 * index / max(lights, 1) + 360 * t / PERIODS[look.effect][look.speed]
        return hsv(hue, 100, look.brightness)
    return hsv(look.hue, look.saturation, look.brightness)


def frame(look: Look, lights: int, t: float = 0.0) -> tuple[int, ...]:
    """The SDK colour values of every LED of a device at `t` seconds (all the same unless the effect is rainbow)."""
    if lights <= 0:
        return ()
    if look.effect != Effect.RAINBOW or not look.on:
        return (aura_value(pixel(look, 0, lights, t)),) * lights
    return tuple(aura_value(pixel(look, i, lights, t)) for i in range(lights))


def swatch(look: Look) -> Rgb | None:
    """The colour a control shows for this look: its colour at full intensity; None for rainbow (all colours)."""
    if look.effect == Effect.RAINBOW:
        return None
    return look.color
