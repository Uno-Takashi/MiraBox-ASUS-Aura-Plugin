"""The key and knob controllers on a fake Stream Dock connection, the real engine and an in-memory SDK."""

from __future__ import annotations

import json

from asus_aura.adapters.streamdock.actions import ACTIONS, action_factory
from asus_aura.adapters.streamdock.actions.keys import PresetKey
from asus_aura.application.engine import AVAILABILITY_KEY, Control, LightingEngine
from asus_aura.domain.availability import Availability, Service
from asus_aura.domain.colors import parse_hex
from asus_aura.domain.errors import ControlFailed
from asus_aura.domain.look import DEFAULT_LOOK, Effect, Look, Speed, preset
from tests.application.fakes import FakeClock, FakeScheduler, FakeSdk, ManualRunner
from tests.factories import BOARD, STRIP


class FakeWS:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(json.loads(message))


class FakePlugin:
    def __init__(self):
        self.ws = FakeWS()
        self.timer = FakeScheduler()


def setup(availability=None):
    sdk = FakeSdk(BOARD, STRIP, **({"availability": availability} if availability else {}))
    runner = ManualRunner()
    engine = LightingEngine(sdk, runner, FakeClock())
    plugin = FakePlugin()
    create = action_factory(engine)

    def place(suffix, settings=None, context=None):
        action = create(f"com.unotakashi.asusaura.{suffix}", context or suffix, settings or {}, plugin)
        action.controller = "Knob" if suffix in ("brightness", "hue", "effect-dial") else "Keypad"
        action.on_appeared()
        return action

    return engine, sdk, runner, plugin, place


def events(plugin, name, context=None):
    return [m for m in plugin.ws.sent if m["event"] == name and (context is None or m.get("context") == context)]


def test_the_factory_knows_every_action():
    engine, _, _, plugin, _ = setup()
    create = action_factory(engine)
    for suffix, cls in ACTIONS.items():
        assert isinstance(create(f"com.unotakashi.asusaura.{suffix}", "c", {}, plugin), cls)
    assert create("com.unotakashi.asusaura.nope", "c", {}, plugin) is None


def test_appearing_follows_the_engine_and_draws_only_what_changed():
    engine, sdk, runner, plugin, place = setup()
    key = place("power")
    assert events(plugin, "setTitle", "power")[0]["payload"]["title"] == ""
    assert AVAILABILITY_KEY in plugin.timer.intervals
    runner.run()  # the availability probe
    images = events(plugin, "setImage", "power")
    assert len(images) == 1  # the probe changed nothing on this key
    key.show(engine.view())
    assert len(events(plugin, "setImage", "power")) == 1
    key.on_did_receive_settings({"target": BOARD.id})
    assert key.target == BOARD.id
    key.on_will_disappear()
    key.on_delete_action({})
    assert plugin.timer.cleared == [AVAILABILITY_KEY] and sdk.calls == []


def test_power_key_takes_control_on_the_first_press_and_toggles():
    engine, sdk, runner, plugin, place = setup()
    key = place("power")
    key.on_key_up({})
    runner.run()
    assert engine.view().control == Control.HELD and not engine.view().default.on
    assert sdk.writes(BOARD.id) == [(0,) * 8]
    key.on_key_up({})
    runner.run()
    assert engine.view().default.on and not events(plugin, "showAlert")


def test_a_refused_or_failed_gesture_shows_the_alert():
    stopped = Availability(registered=True, service=Service.STOPPED)
    engine, sdk, runner, plugin, place = setup(stopped)
    key = place("power")
    runner.run()
    key.on_key_up({})
    assert len(events(plugin, "showAlert", "power")) == 1 and sdk.calls == []

    engine, sdk, runner, plugin, place = setup()
    sdk.fail["acquire"] = ControlFailed("refused")
    key = place("power")
    key.on_key_up({})
    runner.run()
    assert len(events(plugin, "showAlert", "power")) == 1


def test_preset_key():
    engine, sdk, runner, plugin, place = setup()
    key = place("preset", {"color": "#b44dff", "effect": "breathing", "brightness": "40", "speed": "slow"})
    assert key.look() == preset(parse_hex("#b44dff"), Effect.BREATHING, 40, Speed.SLOW)
    assert key.name() == "#B44DFF"
    key.on_did_receive_settings({"color": "nonsense", "name": " violet light "})
    assert key.look() == preset(parse_hex("#ffffff")) and key.name() == "VIOLET LIGHT"
    assert PresetKey.name(key) == "VIOLET LIGHT"
    key.on_did_receive_settings({"color": "#00ff00", "target": STRIP.id})
    key.on_key_up({})
    runner.run()
    assert engine.view().look(STRIP.id) == preset(parse_hex("#00ff00"))


def test_effect_key_steps_and_takes_the_speed():
    engine, _, runner, _, place = setup()
    key = place("effect", {"speed": "fast"})
    key.on_key_up({})
    assert (engine.view().default.effect, engine.view().default.speed) == (Effect.BREATHING, Speed.FAST)
    key.on_did_receive_settings({})
    key.on_key_up({})
    assert (engine.view().default.effect, engine.view().default.speed) == (Effect.CYCLE, Speed.FAST)


def test_release_key():
    engine, sdk, runner, plugin, place = setup()
    place("power").on_key_up({})
    runner.run()
    release = place("release")
    assert release.target == ""
    release.on_key_up({})
    runner.run()
    assert engine.view().control == Control.RELEASED and sdk.calls[-1] == "release"
    place("power").on_key_up({})
    runner.run()
    sdk.fail["release"] = ControlFailed("busy")
    release.on_key_up({})
    runner.run()
    assert len(events(plugin, "showAlert", "release")) == 1


def test_brightness_knob():
    engine, _, runner, _, place = setup()
    knob = place("brightness", {"step": "10", "theme": "rgb"})
    knob.on_dial_rotate({"ticks": -2})
    assert engine.view().default.brightness == 80
    knob.on_dial_rotate({"ticks": 0})
    knob.on_dial_rotate({"ticks": "x"})
    knob.on_dial_rotate({})
    assert engine.view().default.brightness == 80
    knob.on_dial_up({})
    assert not engine.view().default.on
    knob.on_did_receive_settings({"step": "7"})
    assert knob.step == 5


def test_hue_knob():
    engine, _, _, _, place = setup()
    knob = place("hue", {"step": "30"})
    knob.on_dial_rotate({"ticks": 1})
    assert (engine.view().default.hue, engine.view().default.saturation) == (30, 100)
    knob.on_dial_rotate({"ticks": 0})
    knob.on_dial_up({})
    assert engine.view().default.saturation == 0 and knob.step == 30


def test_effect_dial_browses_then_applies():
    engine, _, _, plugin, place = setup()
    dial = place("effect-dial", {"speed": "slow"})
    before = len(events(plugin, "setImage", "effect-dial"))
    dial.on_dial_rotate({"ticks": 5})
    assert dial.browsed == Effect.RAINBOW and engine.view().default == DEFAULT_LOOK  # nothing changed yet
    assert len(events(plugin, "setImage", "effect-dial")) == before + 1
    dial.on_dial_rotate({"ticks": -1})
    dial.on_dial_rotate({"ticks": 0})
    assert dial.browsed == Effect.CYCLE
    dial.on_dial_up({})
    assert dial.browsed is None and engine.view().default == Look(effect=Effect.CYCLE, speed=Speed.SLOW)
    dial.on_dial_up({})  # pressing without turning applies the current effect again
    assert engine.view().default.effect == Effect.CYCLE


def test_the_property_inspector_lists_and_finds_devices():
    engine, sdk, runner, plugin, place = setup()
    knob = place("brightness")
    runner.run()
    knob.on_send_to_plugin({"request": "listDevices"})
    [answer] = events(plugin, "sendToPropertyInspector", "brightness")
    assert answer["payload"] == {"devices": [], "listed": False, "available": True, "reason": "", "error": None}
    assert sdk.calls == []  # listing what is known asks nothing of the SDK
    knob.on_send_to_plugin({"request": "findDevices"})
    runner.run()
    found = events(plugin, "sendToPropertyInspector", "brightness")[-1]["payload"]
    assert found["listed"] and [d["label"] for d in found["devices"]] == ["MAINBOARD", "LED STRIP"]
    knob.on_send_to_plugin({"request": "other"})


def test_finding_devices_when_the_sdk_is_unavailable_answers_why():
    missing = Availability(registered=False)
    engine, sdk, runner, plugin, place = setup(missing)
    knob = place("hue")
    runner.run()
    knob.on_send_to_plugin({"request": "findDevices"})
    payload = events(plugin, "sendToPropertyInspector", "hue")[-1]["payload"]
    assert not payload["available"] and "not installed" in payload["reason"] and sdk.calls == []
