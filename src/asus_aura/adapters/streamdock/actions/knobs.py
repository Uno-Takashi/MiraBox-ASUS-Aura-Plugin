"""The knobs. A turn changes at once and is written as one change however fast the knob spins; the press acts on
release (dialUp). Each knob shows layout A of the control bar in the theme its settings choose.

- brightness  (com.unotakashi.asusaura.brightness):  turn: brightness +- step (1, 5 or 10 %), clamped 0..100;
  press: on / off. settings: {"target", "step", "theme": mono|rgb|status}
- hue         (com.unotakashi.asusaura.hue):         turn: hue +- step (5, 10, 15 or 30 degrees), around the colour
  wheel; press: white and back. settings: {"target", "step", "theme"}
- effect-dial (com.unotakashi.asusaura.effect-dial): turn: browse the effects (clamped at both ends; nothing
  changes yet); press: apply the one shown. settings: {"target", "speed", "theme"}
"""

from __future__ import annotations

from ....application.engine import EngineView
from ....domain.look import (
    BRIGHTNESS_STEPS,
    DEFAULT_BRIGHTNESS_STEP,
    DEFAULT_HUE_STEP,
    EFFECTS,
    HUE_STEPS,
    Effect,
    brighter,
    hue_turned,
    parse_choice,
    parse_speed,
    toggled,
    white_toggled,
    with_effect,
)
from .. import presenter
from .base import AuraAction


def _ticks(payload: dict) -> int:
    try:
        return int(payload.get("ticks") or 0)
    except (TypeError, ValueError):
        return 0


class BrightnessKnob(AuraAction):
    @property
    def step(self) -> int:
        return parse_choice(self.settings.get("step"), BRIGHTNESS_STEPS, DEFAULT_BRIGHTNESS_STEP)

    def url(self, view: EngineView) -> str:
        return presenter.knob_url(presenter.brightness_knob(view, self.target, self.settings.get("theme")))

    def on_dial_rotate(self, payload: dict) -> None:
        ticks, step = _ticks(payload), self.step
        if ticks:
            self.change(lambda look: brighter(look, ticks, step))

    def on_dial_up(self, payload: dict) -> None:
        self.change(toggled)


class HueKnob(AuraAction):
    @property
    def step(self) -> int:
        return parse_choice(self.settings.get("step"), HUE_STEPS, DEFAULT_HUE_STEP)

    def url(self, view: EngineView) -> str:
        return presenter.knob_url(presenter.hue_knob(view, self.target, self.settings.get("theme")))

    def on_dial_rotate(self, payload: dict) -> None:
        ticks, step = _ticks(payload), self.step
        if ticks:
            self.change(lambda look: hue_turned(look, ticks, step))

    def on_dial_up(self, payload: dict) -> None:
        self.change(white_toggled)


class EffectDial(AuraAction):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.browsed: Effect | None = None  # the effect shown while turning, not yet applied

    def url(self, view: EngineView) -> str:
        return presenter.knob_url(presenter.effect_dial(view, self.target, self.browsed, self.settings.get("theme")))

    def on_dial_rotate(self, payload: dict) -> None:
        ticks = _ticks(payload)
        if not ticks:
            return
        current = self.browsed or self.engine.view().look(self.target).effect
        index = min(max(EFFECTS.index(current) + ticks, 0), len(EFFECTS) - 1)
        self.browsed = EFFECTS[index]
        self.show(self.engine.view())

    def on_dial_up(self, payload: dict) -> None:
        effect = self.browsed or self.engine.view().look(self.target).effect
        speed = parse_speed(self.settings.get("speed"))
        self.browsed = None
        self.change(lambda look: with_effect(look, effect, speed))
        self.show(self.engine.view())
