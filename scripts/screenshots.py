"""Render the documentation images into docs/images from the plugin's own drawing code (the real presenter on
example engine views, so the pictures are exactly what the plugin sends).

    uv run python scripts/screenshots.py

- key-states.png   key faces (2x) in their states
- knob-states.png  control-bar segments (2x): the three knobs in their states, in the mono, rgb and status themes
- icons.png        the plugin, category and action icons
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from asus_aura.adapters import render  # noqa: E402
from asus_aura.adapters.streamdock import presenter  # noqa: E402
from asus_aura.application.engine import Control, EngineView  # noqa: E402
from asus_aura.domain.availability import Availability, Service  # noqa: E402
from asus_aura.domain.devices import AuraDevice  # noqa: E402
from asus_aura.domain.look import Effect, Look  # noqa: E402

OUT = ROOT / "docs" / "images"
BOARD = AuraDevice("00010000-aura-mainboard-1", 0, "AURA Mainboard", 0x00010000, 8)
READY = Availability(registered=True, service=Service.RUNNING)
VIOLET = Look(hue=275, saturation=70, brightness=80)


def held(look: Look, **changes) -> EngineView:
    return replace(EngineView(READY, Control.HELD, (BOARD,), True, (), look), **changes)


VIEWS = [
    (held(VIOLET), "On"),
    (held(replace(VIOLET, on=False)), "Off"),
    (held(replace(VIOLET, effect=Effect.RAINBOW, brightness=60)), "Rainbow"),
    (held(replace(VIOLET, brightness=85), pending=frozenset({""})), "Pending"),
    (EngineView(READY), "Released"),
    (EngineView(Availability(registered=True, service=Service.STOPPED)), "Service off"),
    (held(VIOLET, control=Control.FAILED, error="taking control: refused"), "Error"),
]


def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)


def sheet(cells: list[tuple[Image.Image, str]], columns: int, scale: int = 2, header: list[str] | None = None) -> Image:
    w, h = cells[0][0].size
    w, h = w * scale, h * scale
    pad, caption, top = 16, 26, 30 if header else 0
    rows = (len(cells) + columns - 1) // columns
    out = Image.new("RGBA", (pad + columns * (w + pad), top + pad + rows * (h + caption + pad)), (32, 33, 36, 255))
    d = ImageDraw.Draw(out)
    for i, text in enumerate(header or []):
        d.text((pad + i * (w + pad), 12), text, font=_font(16), fill=(232, 234, 237, 255))
    for i, (img, text) in enumerate(cells):
        x = pad + (i % columns) * (w + pad)
        y = top + pad + (i // columns) * (h + caption + pad)
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=(0, 0, 0, 255))
        big = img.resize((w, h), Image.LANCZOS)
        out.alpha_composite(big, (x, y))
        d.text((x, y + h + 5), text, font=_font(15), fill=(189, 193, 198, 255))
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    keys = []
    for view, text in VIEWS:
        keys.append((render.draw_key(presenter.power_key(view, "")), f"Power: {text}"))
    keys.append((render.draw_key(presenter.preset_key(held(VIOLET), "", "VIOLET")), "Preset"))
    for effect in Effect:
        look = replace(VIOLET, effect=effect)
        keys.append((render.draw_key(presenter.effect_key(held(look), "")), f"Effect: {effect.value}"))
    keys.append((render.draw_key(presenter.release_key(held(VIOLET))), "Release"))
    keys.append((render.draw_key(presenter.release_key(EngineView(READY))), "Release: released"))
    sheet(keys, 5).save(OUT / "key-states.png")

    knobs = []
    for view, text in VIEWS:
        for theme in render.THEMES:
            knobs.append((render.draw_knob(presenter.brightness_knob(view, "", theme)), f"Brightness: {text}"))
    for view, text in (VIEWS[0], (held(replace(VIOLET, saturation=0)), "White")):
        for theme in render.THEMES:
            knobs.append((render.draw_knob(presenter.hue_knob(view, "", theme)), f"Hue: {text}"))
    for browsed, text in ((None, "Active"), (Effect.RAINBOW, "Browsing")):
        for theme in render.THEMES:
            knobs.append((render.draw_knob(presenter.effect_dial(held(VIOLET), "", browsed, theme)), f"Effect: {text}"))
    sheet(knobs, 3, header=list(render.THEMES)).save(OUT / "knob-states.png")

    icons = [(render.icon("plugin", 144), "plugin"), (render.icon("plugin", 144, margin=0.04), "category")]
    icons += [(render.icon(name, 144), name) for name in render.ICONS if name != "plugin"]
    sheet(icons, 7, scale=1).save(OUT / "icons.png")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
