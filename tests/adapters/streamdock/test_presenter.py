"""The presenter: the engine's view and an action's settings -> the pictures of every state."""

from __future__ import annotations

from dataclasses import replace

from asus_aura.adapters.streamdock import presenter
from asus_aura.application.engine import Control, EngineView
from asus_aura.domain.availability import Availability, Service
from asus_aura.domain.look import Effect
from tests.factories import BOARD, DRAM1, DRAM2, READY, VIOLET, held

STOPPED = Availability(registered=True, service=Service.STOPPED)


def test_states():
    assert presenter.state(EngineView(STOPPED), "") == presenter.UNAVAILABLE
    assert presenter.state(held(control=Control.FAILED), "") == presenter.FAILED
    assert presenter.state(held(), "missing") == presenter.SETUP
    assert presenter.state(EngineView(READY), "") == presenter.RELEASED
    assert presenter.state(EngineView(), "any-id") == presenter.RELEASED  # nothing listed yet: not "set up"
    assert presenter.state(held(), BOARD.id) == presenter.HELD


def test_labels_and_themes():
    v = held(devices=(BOARD, DRAM1, DRAM2))
    assert presenter.target_label(v, "") == "LIGHTING" and presenter.target_label(v, DRAM2.id) == "DRAM 2"
    assert presenter.target_label(EngineView(), "x") == "DEVICE"
    assert presenter.theme("rgb") == "rgb" and presenter.theme(None) == "mono" and presenter.theme("x") == "mono"


def test_power_key():
    assert presenter.power_key(held(), "") == presenter.KeyPicture("power-on", "ON")
    assert presenter.power_key(held(replace(VIOLET, on=False)), "") == presenter.KeyPicture("power-off", "OFF")
    assert presenter.power_key(EngineView(READY), "").caption == "RELEASED"
    assert presenter.power_key(EngineView(STOPPED), "") == presenter.KeyPicture("power-off", "SERVICE OFF", dim=True)
    assert presenter.power_key(held(control=Control.FAILED), "").caption == "ERROR"
    assert presenter.power_key(held(), "missing").caption == "SET UP"
    odd = Availability(registered=True, service=Service.UNKNOWN, supported=True)
    assert presenter._not_held(EngineView(replace(odd, registered=False)), presenter.UNAVAILABLE, "x").caption
    blank = presenter._not_held(EngineView(), presenter.UNAVAILABLE, "x")
    assert blank.caption == "UNAVAILABLE" and blank.dim


def test_preset_effect_and_release_keys():
    assert presenter.preset_key(held(), "", "VIOLET") == presenter.KeyPicture("preset", "VIOLET")
    assert presenter.preset_key(EngineView(READY), "", "VIOLET").caption == "VIOLET"  # works from Armoury Crate too
    assert presenter.preset_key(EngineView(STOPPED), "", "VIOLET").dim
    assert presenter.preset_key(held(), "missing", "VIOLET").caption == "SET UP"
    rainbow = held(replace(VIOLET, effect=Effect.RAINBOW))
    assert presenter.effect_key(rainbow, "") == presenter.KeyPicture("effect-rainbow", "RAINBOW")
    assert presenter.effect_key(held(replace(VIOLET, on=False)), "").caption == "OFF"
    assert presenter.effect_key(EngineView(READY), "").caption == "RELEASED"
    assert presenter.release_key(held()) == presenter.KeyPicture("release", "RELEASE")
    assert presenter.release_key(EngineView(READY)) == presenter.KeyPicture("release", "RELEASED", dim=True)
    assert presenter.release_key(held(control=Control.FAILED)).caption == "ERROR"
    assert presenter.release_key(EngineView(STOPPED)).dim
    assert presenter.key_url(presenter.release_key(held())).startswith("data:image/png")


def test_brightness_knob():
    p = presenter.brightness_knob(held(), "", "rgb")
    assert (p.value, p.unit, p.caption, p.level, p.swatch, p.theme) == ("80", "%", "STATIC", 0.8, "solid", "rgb")
    c = VIOLET.color
    assert p.color == (c.r, c.g, c.b)  # the look's colour at full intensity
    off = presenter.brightness_knob(held(replace(VIOLET, on=False)), "")
    assert (off.value, off.caption, off.swatch, off.level) == ("OFF", "LIGHTS OFF", "hollow", 0.0)
    rainbow = presenter.brightness_knob(held(replace(VIOLET, effect=Effect.RAINBOW)), "")
    assert rainbow.rainbow and rainbow.swatch == "rainbow" and rainbow.color is None
    pending = presenter.brightness_knob(held(pending=frozenset({""})), BOARD.id)
    assert pending.pending
    for view, caption, tone in (
        (EngineView(STOPPED), "SERVICE OFF", "critical"),
        (EngineView(replace(STOPPED, registered=True, service=Service.MISSING)), "SERVICE OFF", "critical"),
        (held(control=Control.FAILED), "ERROR", "critical"),
        (held(), "SET UP", "error"),
        (EngineView(READY), "RELEASED", "released"),
    ):
        target = "missing" if caption == "SET UP" else ""
        p = presenter.brightness_knob(view, target)
        assert (p.caption, p.tone, p.value, p.faded) == (caption, tone, "--", True)
    assert presenter.brightness_knob(EngineView(Availability(supported=False)), "").caption == "WINDOWS ONLY"


def test_hue_knob():
    p = presenter.hue_knob(held(), "")
    assert (p.value, p.caption, p.bar, round(p.level, 3)) == ("275", "HUE", "hue", round(275 / 360, 3))
    assert presenter.hue_knob(held(replace(VIOLET, saturation=0)), "").value == "WHITE"
    assert presenter.hue_knob(held(replace(VIOLET, on=False)), "").value == "OFF"
    assert presenter.hue_knob(held(replace(VIOLET, effect=Effect.RAINBOW)), "").caption == "RAINBOW"
    assert presenter.hue_knob(EngineView(READY), "").caption == "RELEASED"


def test_effect_dial():
    p = presenter.effect_dial(held(), "", None)
    assert (p.value, p.caption, p.bar, p.dots, p.chosen) == ("STATIC", "ACTIVE", "dots", 4, 0)
    browsing = presenter.effect_dial(held(), "", Effect.RAINBOW)
    assert (browsing.value, browsing.caption, browsing.chosen) == ("RAINBOW", "PRESS", 3)
    assert presenter.effect_dial(held(replace(VIOLET, on=False)), "", None).caption == "PRESS"
    assert presenter.effect_dial(EngineView(READY), "", Effect.CYCLE).chosen == 2
    assert presenter.knob_url(p).startswith("data:image/png")


def test_busy_when_the_command_line_holds_the_lighting():
    busy = held(control=Control.FAILED, busy=True)
    assert presenter.state(busy, "") == presenter.BUSY
    assert presenter.power_key(busy, "").caption == "BUSY"
    assert presenter.preset_key(busy, "", "VIOLET").caption == "BUSY"
    assert presenter.release_key(busy) == presenter.KeyPicture("release", "BUSY", dim=True)
    knob = presenter.brightness_knob(busy, "", "status")
    assert (knob.caption, knob.tone, knob.value, knob.faded) == ("BUSY", "error", "--", True)
