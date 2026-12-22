"""Colours: RGB triples, "#rrggbb" strings, HSV, and the 24-bit value the Aura SDK takes (0x00BBGGRR).

The SDK's `IAuraRgbLight.Color` holds red in bits 0-7, green in bits 8-15 and blue in bits 16-23 (ASUS's Aura SDK
reference, IAuraRgbLight); `aura_value` packs that and nothing else.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import InvalidValue

_HEX = re.compile(r"#?([0-9a-fA-F]{6})")


@dataclass(frozen=True)
class Rgb:
    r: int
    g: int
    b: int

    def __post_init__(self) -> None:
        for v in (self.r, self.g, self.b):
            if not 0 <= v <= 255:
                raise InvalidValue(f"colour channel {v} is not 0..255")

    @property
    def hex(self) -> str:
        return f"#{self.r:02X}{self.g:02X}{self.b:02X}"


BLACK = Rgb(0, 0, 0)
WHITE = Rgb(255, 255, 255)


def parse_hex(text: str) -> Rgb:
    """ "#b44dff" or "B44DFF" -> Rgb. Raises InvalidValue."""
    m = _HEX.fullmatch(str(text).strip())
    if not m:
        raise InvalidValue(f"{text!r}: a colour is #rrggbb")
    n = int(m.group(1), 16)
    return Rgb((n >> 16) & 255, (n >> 8) & 255, n & 255)


def aura_value(c: Rgb) -> int:
    """The SDK's colour value: 0x00BBGGRR."""
    return c.r | (c.g << 8) | (c.b << 16)


def from_aura_value(value: int) -> Rgb:
    return Rgb(value & 255, (value >> 8) & 255, (value >> 16) & 255)


def wrap_hue(hue: float) -> float:
    """`hue` on the colour wheel, 0 <= h < 360 (float `%` can give 360.0 for a tiny negative hue)."""
    h = hue % 360
    return 0.0 if h >= 360 else h


def hsv(hue: float, saturation: float, value: float) -> Rgb:
    """HSV to RGB: hue in degrees (any value, taken modulo 360), saturation and value 0..100."""
    h = (hue % 360) / 60
    s = min(max(saturation, 0), 100) / 100
    v = min(max(value, 0), 100) / 100
    i = int(h) % 6
    f = h - int(h)
    p, q, t = v * (1 - s), v * (1 - s * f), v * (1 - s * (1 - f))
    r, g, b = ((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))[i]
    return Rgb(round(r * 255), round(g * 255), round(b * 255))


def to_hsv(c: Rgb) -> tuple[int, int, int]:
    """RGB to (hue 0..359, saturation 0..100, value 0..100), rounded."""
    hue, saturation, value = to_hsv_exact(c)
    return round(hue) % 360, round(saturation), round(value)


def to_hsv_exact(c: Rgb) -> tuple[float, float, float]:
    """RGB to (hue 0 <= h < 360, saturation 0..100, value 0..100), unrounded (so a colour survives the round trip)."""
    r, g, b = c.r / 255, c.g / 255, c.b / 255
    hi, lo = max(r, g, b), min(r, g, b)
    delta = hi - lo
    if delta == 0:
        hue = 0.0
    elif hi == r:
        hue = 60 * (((g - b) / delta) % 6)
    elif hi == g:
        hue = 60 * ((b - r) / delta + 2)
    else:
        hue = 60 * ((r - g) / delta + 4)
    saturation = 0.0 if hi == 0 else delta / hi * 100
    return wrap_hue(hue), saturation, hi * 100


def readable(c: Rgb, minimum: float = 0.45) -> Rgb:
    """The colour lightened until it shows on black (pure blue is hard to read on a dark control bar).

    Mixes with white until the relative luminance reaches `minimum`; brighter colours stay as they are.
    """

    def luminance(x: Rgb) -> float:
        def lin(v: int) -> float:
            s = v / 255
            return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

        return 0.2126 * lin(x.r) + 0.7152 * lin(x.g) + 0.0722 * lin(x.b)

    out = c
    t = 0.0
    while luminance(out) < minimum and t < 1:
        t = min(1.0, t + 0.05)
        out = Rgb(*(round(v + (255 - v) * t) for v in (c.r, c.g, c.b)))
    return out
