"""The plugin folder: every manifest action has a controller, its images at the right sizes and a property
inspector, and the committed images and design sources are the ones the scripts draw."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from asus_aura.adapters.streamdock.actions import ACTIONS

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "com.unotakashi.asusaura.sdPlugin"
MANIFEST = json.loads((PLUGIN / "manifest.json").read_text(encoding="utf-8"))
KNOBS = {"brightness", "hue", "effect-dial"}


def size(path: str) -> tuple[int, int]:
    with Image.open(PLUGIN / path) as img:
        return img.size


def test_windows_only():
    assert MANIFEST["CodePath"] == MANIFEST["CodePathWin"] == "AsusAura.exe"
    assert "CodePathMac" not in MANIFEST
    assert [o["Platform"] for o in MANIFEST["OS"]] == ["windows"]
    assert "Unofficial" in MANIFEST["Name"] and "not affiliated with ASUS" in MANIFEST["Description"]


def test_every_action_is_registered_with_its_controller_images_and_property_inspector():
    uuids = [a["UUID"] for a in MANIFEST["Actions"]]
    assert [u.rsplit(".", 1)[-1] for u in uuids] == list(ACTIONS)
    for action in MANIFEST["Actions"]:
        suffix = action["UUID"].rsplit(".", 1)[-1]
        assert action["UUID"] == f"com.unotakashi.asusaura.{suffix}"
        assert action["Controllers"] == (["Knob"] if suffix in KNOBS else ["Keypad"])
        assert size(action["Icon"]) == (72, 72)
        [state] = action["States"]
        assert size(state["Image"]) == ((176, 112) if suffix in KNOBS else (144, 144))
        page = (PLUGIN / action["PropertyInspectorPath"]).read_text(encoding="utf-8")
        assert 'src="pi.js"' in page
        assert ('data-setting="target"' in page) == (suffix != "release")
        assert ('data-setting="theme"' in page) == (suffix in KNOBS)


def test_plugin_and_category_icons():
    assert size(MANIFEST["Icon"]) == (144, 144)
    assert size(MANIFEST["CategoryIcon"]) == (56, 56)


def test_the_design_sources_are_the_icon_grids():
    from asus_aura.adapters.render import svg

    final = ROOT / "design" / "final"
    assert (final / "plugin.svg").read_text(encoding="utf-8") == svg("plugin")
    assert (final / "key-effect-rainbow.svg").read_text(encoding="utf-8") == svg("effect-rainbow")
    assert {p.stem for p in final.glob("icon-*.svg")} == {f"icon-{a}" for a in ACTIONS}
