import pytest

from asus_aura.domain.colors import BLACK, WHITE, Rgb, aura_value, from_aura_value, hsv, parse_hex, readable, to_hsv
from asus_aura.domain.errors import InvalidValue


def test_hex_round_trip_and_errors():
    assert parse_hex("#b44dff") == Rgb(0xB4, 0x4D, 0xFF) == parse_hex(" B44DFF ")
    assert parse_hex("#b44dff").hex == "#B44DFF"
    for bad in ("", "#fff", "red", "#12345g", None):
        with pytest.raises(InvalidValue):
            parse_hex(bad)
    with pytest.raises(InvalidValue):
        Rgb(256, 0, 0)


def test_the_sdk_value_is_0x00bbggrr():
    assert aura_value(Rgb(0x11, 0x22, 0x33)) == 0x00332211
    assert from_aura_value(0x00332211) == Rgb(0x11, 0x22, 0x33)
    assert aura_value(WHITE) == 0xFFFFFF and aura_value(BLACK) == 0


@pytest.mark.parametrize(
    "rgb, expected",
    [
        (Rgb(255, 0, 0), (0, 100, 100)),
        (Rgb(0, 255, 0), (120, 100, 100)),
        (Rgb(0, 0, 255), (240, 100, 100)),
        (Rgb(255, 0, 255), (300, 100, 100)),
        (Rgb(255, 255, 255), (0, 0, 100)),
        (Rgb(0, 0, 0), (0, 0, 0)),
        (Rgb(128, 64, 64), (0, 50, 50)),
    ],
)
def test_hsv_round_trips(rgb, expected):
    assert to_hsv(rgb) == expected
    h, s, v = expected
    back = hsv(h, s, v)
    assert all(abs(a - b) <= 1 for a, b in zip((back.r, back.g, back.b), (rgb.r, rgb.g, rgb.b), strict=True))


def test_hsv_takes_any_hue_and_clamps_the_rest():
    assert hsv(360 + 120, 100, 100) == Rgb(0, 255, 0)
    assert hsv(-120, 100, 100) == Rgb(0, 0, 255)
    assert hsv(0, 150, -5) == Rgb(0, 0, 0)
    for hue in range(0, 360, 30):
        c = hsv(hue, 100, 100)
        assert max(c.r, c.g, c.b) == 255


def test_readable_lightens_dark_colours_only():
    assert readable(Rgb(255, 255, 0)) == Rgb(255, 255, 0)
    blue = readable(Rgb(0, 0, 255))
    assert blue != Rgb(0, 0, 255) and blue.r > 0 and blue.b == 255
    assert readable(BLACK, minimum=2.0) == WHITE  # it stops at white
