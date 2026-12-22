"""The presenter: turns the engine's `EngineView` and an action's settings into plain pictures, and those into image
URLs. Every state the design sheets showed is decided here: on, off, effect running, pending, released to Armoury
Crate, unavailable, and set up (a target that names no listed device)."""

from __future__ import annotations

from dataclasses import replace

from ...application.engine import Control, EngineView
from ...domain.colors import Rgb, readable
from ...domain.devices import ALL, labels
from ...domain.effects import swatch
from ...domain.look import EFFECT_NAMES, EFFECTS, Effect
from ..render import DEFAULT_THEME, THEMES, KeyPicture, KnobPicture, data_url, draw_key, draw_knob

HELD, RELEASED, UNAVAILABLE, FAILED, BUSY, SETUP = "held", "released", "unavailable", "failed", "busy", "setup"


def state(view: EngineView, target: str) -> str:
    """Which of the states a key or knob on `target` shows."""
    if not view.available:
        return UNAVAILABLE
    if view.control == Control.FAILED:
        return BUSY if view.busy else FAILED
    if not view.has_target(target):
        return SETUP
    return HELD if view.control == Control.HELD else RELEASED


def target_label(view: EngineView, target: str) -> str:
    if target == ALL:
        return "LIGHTING"
    return labels(view.devices).get(target, "DEVICE")


def theme(setting: object) -> str:
    return setting if setting in THEMES else DEFAULT_THEME


def _rgb(c: Rgb) -> tuple[int, int, int]:
    return c.r, c.g, c.b


# --- keys -------------------------------------------------------------------------------------------------

STATE_CAPTIONS = {RELEASED: "RELEASED", FAILED: "ERROR", BUSY: "BUSY", SETUP: "SET UP"}


def _not_held(view: EngineView, s: str, icon: str) -> KeyPicture:
    if s == UNAVAILABLE:
        caption = view.availability.caption if view.availability else ""
        return KeyPicture(icon, caption or "UNAVAILABLE", dim=True)
    return KeyPicture(icon, STATE_CAPTIONS[s])


def power_key(view: EngineView, target: str) -> KeyPicture:
    s, look = state(view, target), view.look(target)
    if s != HELD:
        return _not_held(view, s, "power-off")
    return KeyPicture("power-on", "ON") if look.on else KeyPicture("power-off", "OFF")


def preset_key(view: EngineView, target: str, name: str) -> KeyPicture:
    s = state(view, target)
    if s == UNAVAILABLE:
        return _not_held(view, s, "preset")
    if s in (FAILED, BUSY, SETUP):
        return KeyPicture("preset", STATE_CAPTIONS[s])
    return KeyPicture("preset", name)


def effect_key(view: EngineView, target: str) -> KeyPicture:
    s, look = state(view, target), view.look(target)
    icon = f"effect-{look.effect.value}"
    if s != HELD:
        return _not_held(view, s, icon)
    return KeyPicture(icon, EFFECT_NAMES[look.effect] if look.on else "OFF")


def release_key(view: EngineView) -> KeyPicture:
    if not view.available:
        return _not_held(view, UNAVAILABLE, "release")
    if view.control == Control.HELD:
        return KeyPicture("release", "RELEASE")
    if view.control == Control.FAILED:
        return KeyPicture("release", "BUSY" if view.busy else "ERROR", dim=True)
    return KeyPicture("release", "RELEASED", dim=True)


def key_url(picture: KeyPicture) -> str:
    return data_url(draw_key(picture))


# --- knobs ------------------------------------------------------------------------------------------------


def _base(view: EngineView, target: str, theme_setting: object) -> tuple[str, KnobPicture]:
    """The state and the picture's common part: the label, the theme, the swatch and the state captions."""
    s, look = state(view, target), view.look(target)
    color = swatch(look)
    picture = KnobPicture(
        label=target_label(view, target),
        value="--",
        theme=theme(theme_setting),
        color=_rgb(color) if color else None,
        accent=_rgb(readable(color)) if color else (255, 255, 255),
    )
    if s == UNAVAILABLE:
        caption = view.availability.caption if view.availability else ""
        return s, _with(picture, caption=caption or "UNAVAILABLE", tone="critical", faded=True, swatch="cross")
    if s == FAILED:
        return s, _with(picture, caption="ERROR", tone="critical", faded=True, swatch="cross")
    if s == BUSY:
        return s, _with(picture, caption="BUSY", tone="error", faded=True)
    if s == SETUP:
        return s, _with(picture, caption="SET UP", tone="error", faded=True)
    if s == RELEASED:
        return s, _with(picture, caption="RELEASED", tone="released", faded=True)
    kind = "rainbow" if color is None else "solid"
    held = _with(picture, swatch=kind if look.on else "hollow", pending=view.is_pending(target))
    return s, held


def _with(p: KnobPicture, **changes) -> KnobPicture:
    return replace(p, **changes)


def brightness_knob(view: EngineView, target: str, theme_setting: object = None) -> KnobPicture:
    s, p = _base(view, target, theme_setting)
    if s != HELD:
        return p
    look = view.look(target)
    if not look.on:
        return _with(p, value="OFF", caption="LIGHTS OFF", level=0.0)
    caption, level = EFFECT_NAMES[look.effect], look.brightness / 100
    return _with(
        p, value=str(look.brightness), unit="%", caption=caption, level=level, rainbow=look.effect == Effect.RAINBOW
    )


def hue_knob(view: EngineView, target: str, theme_setting: object = None) -> KnobPicture:
    s, p = _base(view, target, theme_setting)
    p = _with(p, bar="hue", level=view.look(target).hue / 360)
    if s != HELD:
        return p
    look = view.look(target)
    if not look.on:
        return _with(p, value="OFF", caption="LIGHTS OFF")
    if look.effect == Effect.RAINBOW:
        return _with(p, value=str(round(look.hue) % 360), caption="RAINBOW")
    if look.saturation == 0:
        return _with(p, value="WHITE")
    return _with(p, value=str(round(look.hue) % 360), caption="HUE")


def effect_dial(view: EngineView, target: str, browsed: Effect | None, theme_setting: object = None) -> KnobPicture:
    s, p = _base(view, target, theme_setting)
    look = view.look(target)
    shown = browsed or look.effect
    p = _with(p, bar="dots", dots=len(EFFECTS), chosen=EFFECTS.index(shown))
    if s != HELD:
        return p
    active = shown == look.effect and look.on
    return _with(p, value=EFFECT_NAMES[shown], caption="ACTIVE" if active else "PRESS")


def knob_url(picture: KnobPicture) -> str:
    return data_url(draw_knob(picture))
