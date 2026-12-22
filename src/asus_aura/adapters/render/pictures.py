"""The pictures the plugin shows, from plain view models (strings, numbers and RGB triples, no domain objects).

- key: a key face, 144 x 144 (black): the chosen "led" icon in white and a caption under it; dimmed when the
  lights are not the plugin's to change. Keys never show the lighting colour (the user's choice).
- knob: one segment of the N4 Pro control bar, 176 x 112, layout A "classic" (the user's choice): a label top
  left, a colour swatch top right, the value large, a caption right (the effect, or why nothing can be changed) and
  a bar along the bottom (brightness, the hue on a spectrum, or one dot per effect).

Knob themes (the `theme` setting): "mono" (white only, like Stream Dock's built-in knobs; the default), "rgb" (the
value, bar and swatch in the current lighting colour) and "status" (white, the swatch in the lighting colour, and
coloured states). Drawn at 4x and scaled down; text uses Pillow's built-in font, so no system font is needed, and
only ASCII is drawn (that font lacks some glyphs).
"""

from __future__ import annotations

import base64
import colorsys
import io
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

from .icons import draw_icon

S = 4  # supersampling
KEY_SIZE = (144, 144)
KNOB_SIZE = (176, 112)
WHITE = (255, 255, 255)
KEY_DIM = (90, 90, 90)
THEMES = ("mono", "rgb", "status")
DEFAULT_THEME = "mono"

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class KeyPicture:
    icon: str  # a name from icons.ICONS
    caption: str = ""  # under the icon, a few capitals
    dim: bool = False  # the lights are not the plugin's to change (released, unavailable)


@dataclass(frozen=True)
class KnobPicture:
    label: str  # top left: "LIGHTING", "MAINBOARD", "DRAM 2"
    value: str  # large: "80", "210", "OFF", "--"
    unit: str = ""  # small after the value: "%"
    caption: str = ""  # right: the effect, or a state ("RELEASED", "UNAVAILABLE", "SET UP")
    tone: str = "normal"  # the caption's colour: normal, released, critical, error, pending
    faded: bool = False  # the value is not the plugin's (released, unavailable)
    swatch: str = "hollow"  # solid, rainbow, hollow, cross
    color: RGB | None = None  # the lighting colour (the swatch, and the rgb theme's accent)
    accent: RGB | None = None  # the lighting colour made readable on black (the rgb theme's value and bar)
    bar: str = "level"  # level (0..1), hue (marker on a spectrum), dots (one per choice)
    level: float = 0.0  # level: 0..1; hue: 0..1 around the wheel
    dots: int = 0  # bar "dots": how many
    chosen: int = -1  # bar "dots": the one filled
    rainbow: bool = False  # the bar shows all colours (the rainbow effect)
    pending: bool = False  # a change not yet written
    theme: str = DEFAULT_THEME


@dataclass(frozen=True)
class _Palette:
    fg: RGB
    track: RGB
    value: RGB
    bar: RGB
    swatch: bool  # draw the real colour in the swatch
    spectrum: bool  # draw rainbows and the hue spectrum in colour
    tones: dict[str, RGB]


GREY = (90, 90, 90)


def palette(p: KnobPicture) -> _Palette:
    accent = p.accent or WHITE
    if p.theme == "rgb":
        track = tuple(round(v * 0.22) for v in accent)
        tones = {"normal": accent, "pending": accent, "released": (156, 163, 175)}
        tones |= {"critical": (239, 68, 68), "error": (245, 166, 35)}
        return _Palette(WHITE, track, accent, accent, True, True, tones)  # type: ignore[arg-type]
    if p.theme == "status":
        tones = {"normal": WHITE, "pending": (96, 165, 250), "released": (45, 212, 191)}
        tones |= {"critical": (239, 68, 68), "error": (245, 166, 35)}
        return _Palette(WHITE, (60, 60, 60), WHITE, WHITE, True, True, tones)
    tones = {k: WHITE for k in ("normal", "pending", "released", "critical", "error")}
    return _Palette(WHITE, (60, 60, 60), WHITE, WHITE, False, False, tones)


def _font(size: float) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size * S)


def _hue(h: float) -> RGB:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, 1.0, 1.0)
    return round(r * 255), round(g * 255), round(b * 255)


class _Canvas:
    def __init__(self, size: tuple[int, int], background=(0, 0, 0, 0)):
        self.size = size
        self.img = Image.new("RGBA", (size[0] * S, size[1] * S), background)
        self.d = ImageDraw.Draw(self.img)

    def width_of(self, text: str, size: float) -> float:
        return self.d.textlength(text, font=_font(size)) / S

    def text(self, x: float, y: float, text: str, size: float, fill: RGB) -> None:
        self.d.text((x * S, y * S), text, font=_font(size), fill=fill)

    def fitted(self, x: float, y: float, text: str, size: float, max_width: float, fill: RGB) -> float:
        """Text shrunk (down to 60 %) until it fits, then cut with '..'; returns its width."""
        s = size
        while s > size * 0.6 and self.width_of(text, s) > max_width:
            s -= 0.5
        while len(text) > 2 and self.width_of(text, s) > max_width:
            text = text[:-3] + ".."
        self.text(x, y + (size - s) * 0.7, text, s, fill)
        return self.width_of(text, s)

    def circle(self, cx: float, cy: float, r: float, fill=None, outline=None, width: float = 0) -> None:
        box = [(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S]
        self.d.ellipse(box, fill=fill, outline=outline, width=round(width * S))

    def done(self) -> Image.Image:
        return self.img.resize(self.size, Image.LANCZOS)


def draw_key(p: KeyPicture) -> Image.Image:
    """A key face: the icon large, the caption under it."""
    c = _Canvas(KEY_SIZE, (0, 0, 0, 255))
    fill = KEY_DIM if p.dim else WHITE
    top, bottom = (14, 104) if p.caption else (20, 124)
    draw_icon(c.img, p.icon, (22 * S, top * S, 122 * S, bottom * S), fill=fill + (255,))
    if p.caption:
        width = min(c.width_of(p.caption, 14), 132)
        c.fitted((KEY_SIZE[0] - width) / 2, 113, p.caption, 14, 132, fill)
    return c.done()


def _swatch(c: _Canvas, p: KnobPicture, pal: _Palette) -> None:
    cx, cy, r = 150, 28, 9
    if p.swatch == "solid":
        c.circle(cx, cy, r, fill=(p.color or WHITE) if pal.swatch else WHITE)
    elif p.swatch == "rainbow":
        if pal.spectrum:
            box = [(cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S]
            for i in range(24):
                c.d.pieslice(box, i * 15 - 90, (i + 1) * 15 - 90 + 1, fill=_hue(i / 24))
        else:
            c.circle(cx, cy, r, fill=WHITE)
    elif p.swatch == "cross":
        tone = pal.tones.get(p.tone, WHITE)
        c.circle(cx, cy, r - 1, outline=tone, width=2)
        c.d.line([(cx - 5.5) * S, (cy + 5.5) * S, (cx + 5.5) * S, (cy - 5.5) * S], fill=tone, width=2 * S)
    else:
        c.circle(cx, cy, r - 1, outline=pal.track, width=2)


def _bar(c: _Canvas, p: KnobPicture, pal: _Palette) -> None:
    x0, y0, x1, y1 = 18, 90, 158, 96
    h = y1 - y0
    if p.bar == "dots" and p.dots > 0:
        gap = (x1 - x0) / p.dots
        for i in range(p.dots):
            cx = x0 + gap * (i + 0.5)
            if i == p.chosen:
                c.circle(cx, (y0 + y1) / 2, 4, fill=pal.bar)
            else:
                c.circle(cx, (y0 + y1) / 2, 3.5, outline=pal.track, width=1.6)
        return
    if p.bar == "hue":
        if pal.spectrum:
            for i in range(round((x1 - x0) * S)):
                x = x0 * S + i
                c.d.line([x, y0 * S, x, y1 * S], fill=_hue(i / ((x1 - x0) * S)))
        else:
            c.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=h / 2 * S, fill=pal.track)
        mx = x0 + (x1 - x0) * min(max(p.level, 0.0), 1.0)
        c.d.rounded_rectangle([(mx - 2) * S, (y0 - 4) * S, (mx + 2) * S, (y1 + 4) * S], radius=2 * S, fill=WHITE)
        return
    c.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=h / 2 * S, fill=pal.track)
    level = min(max(p.level, 0.0), 1.0)
    if level <= 0:
        return
    span = max(h, (x1 - x0) * level)
    if p.rainbow and pal.spectrum:
        for i in range(round(span * S)):
            x = x0 * S + i
            c.d.line([x, y0 * S, x, y1 * S], fill=_hue(i / ((x1 - x0) * S)))
    else:
        c.d.rounded_rectangle([x0 * S, y0 * S, (x0 + span) * S, y1 * S], radius=h / 2 * S, fill=pal.bar)


def draw_knob(p: KnobPicture) -> Image.Image:
    """A control-bar segment, layout A."""
    pal = palette(p)
    c = _Canvas(KNOB_SIZE)
    c.fitted(18, 20, p.label, 15, 120, pal.fg)
    _swatch(c, p, pal)
    value_fill = GREY if p.faded else pal.value
    caption_width = c.width_of(p.caption, 12) if p.caption else 0
    room = 160 - 17 - (caption_width + 12 if p.caption else 0) - (c.width_of(p.unit, 15) + 3 if p.unit else 0)
    width = c.fitted(17, 44, p.value, 30, max(40, room), value_fill)
    if p.unit:
        c.text(17 + width + 3, 57, p.unit, 15, value_fill)
    if p.caption:
        c.text(160 - caption_width, 61, p.caption, 12, pal.tones.get(p.tone, WHITE))
    if p.pending:
        c.circle(164, 50, 3, fill=pal.tones["pending"])
    _bar(c, p, pal)
    return c.done()


def data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
