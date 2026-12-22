import pytest

from asus_aura.domain.colors import Rgb, hsv, parse_hex
from asus_aura.domain.errors import InvalidValue
from asus_aura.domain.look import (
    DEFAULT_LOOK,
    EFFECTS,
    Effect,
    Look,
    Speed,
    brighter,
    hue_turned,
    next_effect,
    parse_brightness,
    parse_choice,
    parse_effect,
    parse_speed,
    preset,
    stepped,
    switched,
    toggled,
    white_toggled,
    with_color,
    with_effect,
)


def test_the_default_look_is_white_static_full():
    assert DEFAULT_LOOK == Look(True, 0, 0, 100, Effect.STATIC, Speed.NORMAL)
    assert DEFAULT_LOOK.color == Rgb(255, 255, 255) and not DEFAULT_LOOK.animated


@pytest.mark.parametrize("bad", [dict(hue=360), dict(hue=-1), dict(saturation=101), dict(brightness=-1)])
def test_values_are_checked(bad):
    with pytest.raises(InvalidValue):
        Look(**bad)


def test_stepped_moves_onto_multiples_and_clamps():
    assert stepped(83, 1, 5) == 85 and stepped(83, -1, 5) == 80 and stepped(85, 1, 5) == 90
    assert stepped(85, -2, 5) == 75 and stepped(98, 3, 5) == 100 and stepped(2, -1, 5) == 0
    assert stepped(50, 0, 5) == 50


def test_power_and_brightness():
    off = toggled(DEFAULT_LOOK)
    assert not off.on and toggled(off).on and switched(off, True).on
    dimmer = brighter(off, -2, 10)
    assert dimmer.on and dimmer.brightness == 80
    assert brighter(DEFAULT_LOOK, 5, 10).brightness == 100


def test_hue_wraps_and_white_becomes_a_colour():
    turned = hue_turned(DEFAULT_LOOK, -1, 10)
    assert (turned.hue, turned.saturation) == (350, 100)
    assert hue_turned(Look(hue=355, saturation=40), 1, 10) == Look(hue=5, saturation=40)
    assert white_toggled(Look(hue=10, saturation=40)).saturation == 0
    assert white_toggled(Look(hue=10, saturation=0)).saturation == 100


def test_effects_wrap_and_presets():
    look = DEFAULT_LOOK
    seen = []
    for _ in EFFECTS:
        look = next_effect(look)
        seen.append(look.effect)
    assert seen == [Effect.BREATHING, Effect.CYCLE, Effect.RAINBOW, Effect.STATIC]
    assert next_effect(Look(effect=Effect.RAINBOW), (Effect.STATIC, Effect.CYCLE)).effect == Effect.STATIC
    assert with_effect(DEFAULT_LOOK, Effect.RAINBOW).speed == Speed.NORMAL
    assert with_effect(DEFAULT_LOOK, Effect.RAINBOW, Speed.FAST).speed == Speed.FAST
    assert Look(effect=Effect.RAINBOW).animated and not Look(on=False, effect=Effect.RAINBOW).animated
    p = preset(Rgb(0x80, 0, 0x80), Effect.BREATHING, 40, Speed.SLOW)
    assert (p.hue, p.saturation, p.brightness, p.effect, p.speed) == (300, 100, 20, Effect.BREATHING, Speed.SLOW)
    for text in ("#b44dff", "#123456", "#ff8000", "#ffffff"):  # the LEDs show the colour as given
        look = preset(parse_hex(text))
        shown, given = hsv(look.hue, look.saturation, look.brightness), parse_hex(text)
        assert max(abs(shown.r - given.r), abs(shown.g - given.g), abs(shown.b - given.b)) <= 2
    assert preset(parse_hex("#b44dff")).color.hex == "#B44DFF"
    assert with_color(toggled(DEFAULT_LOOK), Rgb(0, 255, 0)).on


def test_settings_parsers():
    assert parse_choice("5", (1, 5, 10), 1) == 5 and parse_choice(10, (1, 5, 10), 1) == 10
    assert parse_choice("7", (1, 5, 10), 1) == 1 and parse_choice(None, (1, 5), 5) == 5
    assert parse_effect("rainbow") == Effect.RAINBOW and parse_effect("x") == Effect.STATIC
    assert parse_speed("fast") == Speed.FAST and parse_speed(None, Speed.SLOW) == Speed.SLOW
    assert parse_brightness("60") == 60 and parse_brightness("150") == 100 and parse_brightness("-3") == 0
    assert parse_brightness("x") == 100 and parse_brightness(None, 50) == 50


def test_the_hue_never_reaches_360():
    look = preset(parse_hex("#ff4433"))  # hue 4.999... as a float
    turned = hue_turned(look, -1, 5)
    assert 0 <= turned.hue < 360
    from asus_aura.domain.colors import wrap_hue

    assert wrap_hue(-1e-15) == 0.0 and wrap_hue(365) == 5 and wrap_hue(-5) == 355
