"""The keys. Each acts on release (keyUp) and shows a white "led" icon with a caption.

- power   (com.unotakashi.asusaura.power):   on / off. Off sets every LED of the target to black while the plugin
  holds control; on brings back the plugin's look. settings: {"target"}
- preset  (com.unotakashi.asusaura.preset):  shows a look: colour, effect, brightness and speed.
  settings: {"target", "color": "#rrggbb", "effect": static|breathing|cycle|rainbow, "brightness": "0".."100",
  "speed": slow|normal|fast, "name": a caption (default: the colour)}
- effect  (com.unotakashi.asusaura.effect):  the next effect, wrapping around (static, breathing, colour cycle,
  rainbow). settings: {"target", "speed"}
- release (com.unotakashi.asusaura.release): hands the lights back to Armoury Crate (ReleaseControl). settings: {}
"""

from __future__ import annotations

from dataclasses import replace
from functools import partial

from ....application.engine import EngineView
from ....domain.colors import WHITE, Rgb, parse_hex
from ....domain.errors import InvalidValue
from ....domain.look import (
    Look,
    next_effect,
    parse_brightness,
    parse_effect,
    parse_speed,
    preset,
    toggled,
)
from .. import presenter
from .base import AuraAction


class PowerKey(AuraAction):
    def url(self, view: EngineView) -> str:
        return presenter.key_url(presenter.power_key(view, self.target))

    def on_key_up(self, payload: dict) -> None:
        self.change(toggled)


class PresetKey(AuraAction):
    def color(self) -> Rgb:
        try:
            return parse_hex(str(self.settings.get("color") or WHITE.hex))
        except InvalidValue:
            return WHITE

    def look(self) -> Look:
        return preset(
            self.color(),
            parse_effect(self.settings.get("effect")),
            parse_brightness(self.settings.get("brightness")),
            parse_speed(self.settings.get("speed")),
        )

    def name(self) -> str:
        name = str(self.settings.get("name") or "").strip().upper()
        return name[:12] if name else self.color().hex

    def url(self, view: EngineView) -> str:
        return presenter.key_url(presenter.preset_key(view, self.target, self.name()))

    def on_key_up(self, payload: dict) -> None:
        look = self.look()
        self.change(lambda _: look)


class EffectKey(AuraAction):
    def url(self, view: EngineView) -> str:
        return presenter.key_url(presenter.effect_key(view, self.target))

    def on_key_up(self, payload: dict) -> None:
        speed = self.settings.get("speed")
        self.change(lambda look: replace(next_effect(look), speed=parse_speed(speed, look.speed)))


class ReleaseKey(AuraAction):
    @property
    def target(self) -> str:
        return ""

    def url(self, view: EngineView) -> str:
        return presenter.key_url(presenter.release_key(view))

    def on_key_up(self, payload: dict) -> None:
        self.engine.release(on_result=partial(_alert_on_failure, self))


def _alert_on_failure(action: AuraAction, ok: bool) -> None:
    if not ok:
        action.show_alert()
