import pytest

from asus_aura.domain.colors import Rgb, aura_value, from_aura_value, hsv
from asus_aura.domain.effects import PERIODS, breath, frame, pixel, swatch
from asus_aura.domain.look import Effect, Look, Speed

RED = Look(hue=0, saturation=100, brightness=100)


def test_static_and_off():
    assert frame(RED, 3) == (0x0000FF,) * 3
    assert frame(Look(on=False, effect=Effect.RAINBOW), 2) == (0, 0)
    assert frame(RED, 0) == ()
    assert frame(Look(hue=0, saturation=100, brightness=50), 1) == (aura_value(hsv(0, 100, 50)),)


def test_breathing_goes_from_dim_to_full_and_back():
    look = Look(hue=0, saturation=100, brightness=100, effect=Effect.BREATHING)
    period = PERIODS[Effect.BREATHING][Speed.NORMAL]
    dim, full = from_aura_value(frame(look, 1, 0)[0]), from_aura_value(frame(look, 1, period / 2)[0])
    assert full == Rgb(255, 0, 0) and 0 < dim.r < 40
    assert breath(0, 4) == pytest.approx(0) and breath(2, 4) == pytest.approx(1) and breath(4, 4) == pytest.approx(0)


def test_colour_cycle_turns_the_hue_and_takes_white_as_full_colour():
    look = Look(hue=0, saturation=0, effect=Effect.CYCLE, speed=Speed.FAST)
    period = PERIODS[Effect.CYCLE][Speed.FAST]
    assert pixel(look, 0, 1, 0) == Rgb(255, 0, 0)
    assert pixel(look, 0, 1, period / 3) == Rgb(0, 255, 0)


def test_rainbow_spreads_the_hues_over_the_leds_and_moves():
    look = Look(effect=Effect.RAINBOW, brightness=100)
    colors = [from_aura_value(v) for v in frame(look, 3, 0)]
    assert colors == [Rgb(255, 0, 0), Rgb(0, 255, 0), Rgb(0, 0, 255)]
    later = frame(look, 3, PERIODS[Effect.RAINBOW][Speed.NORMAL] / 3)
    assert [from_aura_value(v) for v in later] == [Rgb(0, 255, 0), Rgb(0, 0, 255), Rgb(255, 0, 0)]


def test_swatch():
    assert swatch(RED) == Rgb(255, 0, 0) and swatch(Look(effect=Effect.RAINBOW)) is None
