"""The pictures and icons (adapters/render): sizes, white-only keys, the themes' colours, the bars."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image

from asus_aura.adapters.render import (
    ICONS,
    KEY_SIZE,
    KNOB_SIZE,
    THEMES,
    KeyPicture,
    KnobPicture,
    data_url,
    draw_key,
    draw_knob,
    icon,
    svg,
)
from asus_aura.adapters.render.icons import GRID, dots
from asus_aura.adapters.render.pictures import palette

VIOLET = (180, 77, 255)


def colours(img: Image.Image) -> set[tuple[int, int, int]]:
    rgb = Image.new("RGB", img.size, (0, 0, 0))
    rgb.paste(img, mask=img.split()[3] if img.mode == "RGBA" else None)
    return {c for _, c in rgb.getcolors(1_000_000)}


def saturated(img: Image.Image) -> bool:
    return any(max(c) - min(c) > 60 for c in colours(img))


def test_every_icon_is_an_11_by_11_grid_and_has_an_svg_source():
    for name, rows in ICONS.items():
        assert len(rows) == GRID and all(len(r) == GRID and set(r) <= set(".#*") for r in rows), name
        assert dots(name)
        assert svg(name).startswith("<svg") and 'viewBox="0 0 144 144"' in svg(name)
    assert 'class="accent"' in svg("power-on") and 'class="accent"' not in svg("power-off")
    assert icon("plugin", 72).size == (72, 72)


def test_keys_are_white_only_and_dim_when_not_the_plugins():
    lit = draw_key(KeyPicture("power-on", "ON"))
    dim = draw_key(KeyPicture("power-off", "RELEASED", dim=True))
    bare = draw_key(KeyPicture("release"))
    assert lit.size == dim.size == bare.size == KEY_SIZE
    assert not saturated(lit) and not saturated(dim)
    assert max(max(c) for c in colours(lit)) == 255 and max(max(c) for c in colours(dim)) < 120
    long = draw_key(KeyPicture("preset", "A VERY LONG CAPTION THAT DOES NOT FIT"))
    assert long.size == KEY_SIZE


@pytest.mark.parametrize("theme", THEMES)
def test_knob_segments_in_every_theme(theme):
    for p in (
        KnobPicture("LIGHTING", "80", "%", "STATIC", swatch="solid", color=VIOLET, accent=VIOLET, level=0.8),
        KnobPicture("LIGHTING", "60", "%", "RAINBOW", swatch="rainbow", level=0.6, rainbow=True),
        KnobPicture("LIGHTING", "OFF", caption="LIGHTS OFF", level=0.0),
        KnobPicture("LIGHTING", "--", caption="SERVICE OFF", tone="critical", faded=True, swatch="cross"),
        KnobPicture("LIGHTING", "275", caption="HUE", swatch="solid", color=VIOLET, bar="hue", level=0.76),
        KnobPicture("LIGHTING", "STATIC", caption="ACTIVE", bar="dots", dots=4, chosen=0, pending=True),
        KnobPicture("A LABEL FAR TOO LONG FOR THE SEGMENT", "A VALUE FAR TOO LONG", "%", "CAPTION"),
    ):
        img = draw_knob(KnobPicture(**{**p.__dict__, "theme": theme}))
        assert img.size == KNOB_SIZE
    on = draw_knob(KnobPicture("L", "80", "%", "STATIC", swatch="solid", color=VIOLET, accent=VIOLET, theme=theme))
    assert saturated(on) == (theme != "mono")  # mono stays white, the colour themes show the lighting colour


def test_the_palettes():
    assert palette(KnobPicture("", "", theme="rgb", accent=VIOLET)).value == VIOLET
    assert palette(KnobPicture("", "", theme="status")).tones["released"] == (45, 212, 191)
    mono = palette(KnobPicture("", "", theme="nonsense"))
    assert set(mono.tones.values()) == {(255, 255, 255)} and not mono.swatch


def test_data_url_is_a_png():
    url = data_url(draw_key(KeyPicture("hue")))
    assert url.startswith("data:image/png;base64,")
    with Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))) as img:
        assert img.size == KEY_SIZE


def test_a_segment_without_caption_or_unit():
    assert draw_knob(KnobPicture("LIGHTING", "WHITE", swatch="solid", color=(255, 255, 255))).size == KNOB_SIZE
