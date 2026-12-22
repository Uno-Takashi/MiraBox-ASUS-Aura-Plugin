"""The controllers: the key and knob actions, by the last part of their manifest UUID."""

from __future__ import annotations

from collections.abc import Callable

from ....application.engine import LightingEngine
from .base import AuraAction
from .keys import EffectKey, PowerKey, PresetKey, ReleaseKey
from .knobs import BrightnessKnob, EffectDial, HueKnob

ACTIONS: dict[str, type[AuraAction]] = {
    "power": PowerKey,
    "preset": PresetKey,
    "effect": EffectKey,
    "release": ReleaseKey,
    "brightness": BrightnessKnob,
    "hue": HueKnob,
    "effect-dial": EffectDial,
}

ActionFactory = Callable[[str, str, dict, object], "AuraAction | None"]


def action_factory(engine: LightingEngine) -> ActionFactory:
    """`create_action(uuid, context, settings, plugin)` for the plugin runtime, with `engine` injected."""

    def create_action(uuid: str, context: str, settings: dict, plugin) -> AuraAction | None:
        cls = ACTIONS.get(uuid.rsplit(".", 1)[-1])
        return cls(uuid, context, settings, plugin, engine) if cls else None

    return create_action
