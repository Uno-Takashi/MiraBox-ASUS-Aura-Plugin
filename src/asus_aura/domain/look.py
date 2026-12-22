"""What the lights should show (`Look`) and how keys and knobs change it.

A look is the plugin's own: the SDK cannot tell what Armoury Crate showed before. The colour is kept as hue and
saturation (taken at full intensity, unrounded, so "#b44dff" comes back as "#b44dff"), and `brightness` sets the
level, so turning the brightness never changes the colour. White is saturation 0.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

from .colors import Rgb, hsv, to_hsv_exact, wrap_hue
from .errors import InvalidValue


class Effect(StrEnum):
    STATIC = "static"
    BREATHING = "breathing"
    CYCLE = "cycle"
    RAINBOW = "rainbow"


class Speed(StrEnum):
    SLOW = "slow"
    NORMAL = "normal"
    FAST = "fast"


EFFECTS: tuple[Effect, ...] = (Effect.STATIC, Effect.BREATHING, Effect.CYCLE, Effect.RAINBOW)
EFFECT_NAMES: dict[Effect, str] = {
    Effect.STATIC: "STATIC",
    Effect.BREATHING: "BREATHING",
    Effect.CYCLE: "COLOR CYCLE",
    Effect.RAINBOW: "RAINBOW",
}

BRIGHTNESS_STEPS = (1, 5, 10)
DEFAULT_BRIGHTNESS_STEP = 5
HUE_STEPS = (5, 10, 15, 30)
DEFAULT_HUE_STEP = 10


@dataclass(frozen=True)
class Look:
    on: bool = True
    hue: float = 0  # degrees, 0 <= hue < 360
    saturation: float = 0  # 0..100; 0 is white
    brightness: int = 100  # 0..100
    effect: Effect = Effect.STATIC
    speed: Speed = Speed.NORMAL

    def __post_init__(self) -> None:
        if not 0 <= self.hue < 360:
            raise InvalidValue(f"hue {self.hue} is not 0..359")
        if not 0 <= self.saturation <= 100:
            raise InvalidValue(f"saturation {self.saturation} is not 0..100")
        if not 0 <= self.brightness <= 100:
            raise InvalidValue(f"brightness {self.brightness} is not 0..100")

    @property
    def color(self) -> Rgb:
        """The chosen colour at full intensity."""
        return hsv(self.hue, self.saturation, 100)

    @property
    def animated(self) -> bool:
        return self.on and self.effect != Effect.STATIC


DEFAULT_LOOK = Look()


def stepped(value: int, ticks: int, step: int, low: int = 0, high: int = 100) -> int:
    """`value` moved `ticks` steps of `step` onto multiples of `step` (83 +1 step of 5 is 85), clamped to low..high."""
    if ticks > 0:
        value = (value // step + ticks) * step
    elif ticks < 0:
        value = (-(-value // step) + ticks) * step
    return min(max(value, low), high)


def toggled(look: Look) -> Look:
    return replace(look, on=not look.on)


def switched(look: Look, on: bool) -> Look:
    return replace(look, on=on)


def brighter(look: Look, ticks: int, step: int) -> Look:
    """Brightness `ticks` steps up or down (clamped 0..100); turning the brightness switches the lights on."""
    return replace(look, brightness=stepped(look.brightness, ticks, step), on=True)


def hue_turned(look: Look, ticks: int, step: int) -> Look:
    """Hue `ticks` steps around the colour wheel (it wraps: a circle has no ends); white becomes a full colour."""
    hue = wrap_hue(look.hue + ticks * step)
    return replace(look, hue=hue, saturation=look.saturation or 100, on=True)


def white_toggled(look: Look) -> Look:
    """White (saturation 0) and back to the full colour of the same hue."""
    return replace(look, saturation=0 if look.saturation else 100, on=True)


def next_effect(look: Look, effects: tuple[Effect, ...] = EFFECTS) -> Look:
    """The next effect, wrapping around like a device button."""
    i = effects.index(look.effect) if look.effect in effects else -1
    return replace(look, effect=effects[(i + 1) % len(effects)], on=True)


def with_effect(look: Look, effect: Effect, speed: Speed | None = None) -> Look:
    return replace(look, effect=effect, speed=speed or look.speed, on=True)


def with_color(look: Look, color: Rgb) -> Look:
    """The hue and saturation of `color` (its intensity is left to the brightness)."""
    hue, saturation, _ = to_hsv_exact(color)
    return replace(look, hue=hue, saturation=saturation, on=True)


def preset(color: Rgb, effect: Effect = Effect.STATIC, brightness: int = 100, speed: Speed = Speed.NORMAL) -> Look:
    """The look of a colour as given: its own intensity goes into the brightness ("#123456" at 100 % is a dark blue,
    brightness 34), so the LEDs show that colour."""
    _, _, value = to_hsv_exact(color)
    return with_color(Look(brightness=round(brightness * value / 100), effect=effect, speed=speed), color)


# --- settings ---------------------------------------------------------------------------------------------


def parse_choice(value: object, choices: tuple[int, ...], default: int) -> int:
    """A numeric setting ("5" or 5) if it is one of `choices`, else the default."""
    try:
        n = int(str(value))
    except (TypeError, ValueError):
        return default
    return n if n in choices else default


def parse_effect(value: object, default: Effect = Effect.STATIC) -> Effect:
    try:
        return Effect(str(value))
    except ValueError:
        return default


def parse_speed(value: object, default: Speed = Speed.NORMAL) -> Speed:
    try:
        return Speed(str(value))
    except ValueError:
        return default


def parse_brightness(value: object, default: int = 100) -> int:
    try:
        n = int(str(value))
    except (TypeError, ValueError):
        return default
    return min(max(n, 0), 100)
