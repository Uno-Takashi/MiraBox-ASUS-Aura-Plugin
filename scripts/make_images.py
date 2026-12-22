"""Draw the plugin's static images and write the final design sources, from the plugin's own drawing code.

    uv run python scripts/make_images.py

com.unotakashi.asusaura.sdPlugin/static/img:
- plugin.png              144 x 144  plugin icon ("led" family: the chip)
- category.png             56 x 56   category icon in the action list
- icon-<action>.png        72 x 72   action icons in the action list, one per action
- key-<action>.png        144 x 144  what a key shows before the plugin draws it (Armoury Crate in control)
- knob-<action>.png       176 x 112  what a knob shows before the plugin draws it

design/final/*.svg: the chosen icons as design sources (the same dot grids, adapters/render/icons.py), named after
the images they become. The PNGs are drawn with Pillow from those grids (the optional resvg renderer of the skill
is not needed for a dot matrix).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from asus_aura.adapters import render  # noqa: E402
from asus_aura.adapters.streamdock import presenter  # noqa: E402
from asus_aura.adapters.streamdock.actions import ACTIONS  # noqa: E402
from asus_aura.application.engine import EngineView  # noqa: E402

OUT = ROOT / "com.unotakashi.asusaura.sdPlugin" / "static" / "img"
FINAL = ROOT / "design" / "final"
ICON_OF = {
    "power": "power-on",
    "preset": "preset",
    "effect": "effect",
    "release": "release",
    "brightness": "brightness",
    "hue": "hue",
    "effect-dial": "effect",
}
KEYS = ("power", "preset", "effect", "release")
KNOBS = ("brightness", "hue", "effect-dial")
KEY_GLYPHS = ("power-on", "power-off", "preset", "release", "effect-static", "effect-breathing", "effect-cycle",
              "effect-rainbow")  # fmt: skip


def first_pictures() -> dict[str, render.KeyPicture | render.KnobPicture]:
    """What each action shows before anything happened: Armoury Crate in control."""
    view = EngineView()
    return {
        "power": presenter.power_key(view, ""),
        "preset": presenter.preset_key(view, "", "#FFFFFF"),
        "effect": presenter.effect_key(view, ""),
        "release": presenter.release_key(view),
        "brightness": presenter.brightness_knob(view, ""),
        "hue": presenter.hue_knob(view, ""),
        "effect-dial": presenter.effect_dial(view, "", None),
    }


def main() -> None:
    assert set(ICON_OF) == set(ACTIONS), "every action needs an icon"
    OUT.mkdir(parents=True, exist_ok=True)
    FINAL.mkdir(parents=True, exist_ok=True)
    render.icon("plugin", 144).save(OUT / "plugin.png")
    render.icon("plugin", 56, margin=0.04).save(OUT / "category.png")
    (FINAL / "plugin.svg").write_text(render.svg("plugin"), encoding="utf-8")
    (FINAL / "category.svg").write_text(render.svg("plugin"), encoding="utf-8")
    for action, name in ICON_OF.items():
        render.icon(name, 72).save(OUT / f"icon-{action}.png")
        (FINAL / f"icon-{action}.svg").write_text(render.svg(name), encoding="utf-8")
    for glyph in KEY_GLYPHS:
        (FINAL / f"key-{glyph}.svg").write_text(render.svg(glyph), encoding="utf-8")
    for action, picture in first_pictures().items():
        if action in KEYS:
            render.draw_key(picture).save(OUT / f"key-{action}.png")
        else:
            render.draw_knob(picture).save(OUT / f"knob-{action}.png")
    print(f"wrote {OUT} and {FINAL}")


if __name__ == "__main__":
    main()
