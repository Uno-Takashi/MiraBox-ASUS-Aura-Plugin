"""The composition roots: the library facade (asus_aura, library) and the plugin (asus_aura.main)."""

import threading

import pytest

import asus_aura
from asus_aura import library
from asus_aura import main as plugin_main
from asus_aura.adapters.aura.unsupported import UnsupportedSdk
from asus_aura.adapters.simulator import SimulatedAuraSdk, shared
from asus_aura.adapters.streamdock.runtime.plugin import Plugin
from asus_aura.application.engine import Control, LightingEngine
from asus_aura.domain.availability import UNSUPPORTED


def test_the_public_api():
    for name in ("open_session", "availability", "Look", "preset", "parse_hex", "AuraDevice", "SdkUnavailable"):
        assert name in asus_aura.__all__ and hasattr(asus_aura, name)
    sdk = shared("1")
    assert asus_aura.availability(sdk).ok
    with asus_aura.open_session(sdk) as aura:
        [board, _] = aura.devices()
        aura.show(asus_aura.preset(asus_aura.parse_hex("#b44dff"), brightness=60), board.id)
        assert sdk.held
    assert not sdk.held


def test_the_sdk_choice():
    assert isinstance(library.default_sdk({}, "linux"), UnsupportedSdk)
    assert library.default_sdk({library.SIMULATOR_ENV: "multi"}) is shared("multi")
    real_status = library.default_sdk({library.SIMULATOR_ENV: "real-status"}, "linux")
    assert isinstance(real_status, SimulatedAuraSdk) and real_status.availability() == UNSUPPORTED
    for off in ("", "0", "false", "no", "off", " OFF "):
        assert library.scenario({library.SIMULATOR_ENV: off}) == ""
    for typo in ("true", "mutli", "real_status", "yes"):
        with pytest.raises(library.SimulatorSetting, match=typo):
            library.default_sdk({library.SIMULATOR_ENV: typo})


def test_the_defaults_come_from_the_environment(monkeypatch):
    monkeypatch.setenv(library.SIMULATOR_ENV, "1")
    assert library.open_session().sdk is shared("1") and library.availability().ok
    assert library.scenario() == "1"


def test_build_plugin_wires_the_engine_into_the_actions():
    engine = plugin_main.build_engine(shared("1"))
    assert isinstance(engine, LightingEngine) and engine.sdk is shared("1")
    plugin = plugin_main.build_plugin(0, "uuid", "registerPlugin", engine, connect=False)
    assert isinstance(plugin, Plugin)
    action = plugin._create_action("com.unotakashi.asusaura.brightness", "k", {}, plugin)
    assert action.engine is engine
    assert plugin._create_action("com.unotakashi.asusaura.nope", "x", {}, plugin) is None


def test_parse_args():
    args = plugin_main.parse_args(["-port", "1", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"])
    assert (args.port, args.pluginUUID, args.registerEvent) == (1, "u", "r")


def test_main_hands_the_lights_back_when_the_connection_closes(monkeypatch):
    sdk = shared("multi")
    engine = LightingEngine(sdk, run_in_background=lambda job: job())
    engine.change("", lambda look: look)  # the plugin holds control
    assert engine.view().control == Control.HELD

    class FakePlugin:
        stopped = threading.Event()

    FakePlugin.stopped.set()  # Stream Dock closes the connection at once
    built = []
    monkeypatch.setattr(plugin_main, "build_engine", lambda sdk=None: engine)
    monkeypatch.setattr(plugin_main, "build_plugin", lambda *a, **k: built.append(a) or FakePlugin())
    plugin_main.main(["-port", "5", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"], startup_delay=0)
    assert built[0][:3] == (5, "u", "r") and engine.view().control == Control.RELEASED and not sdk.held


def test_main_logs_when_the_hand_back_does_not_finish(monkeypatch):
    errors = []

    class Stuck:
        def close(self, timeout):
            return False

    class FakePlugin:
        stopped = threading.Event()

    FakePlugin.stopped.set()
    monkeypatch.setattr(plugin_main, "build_engine", lambda sdk=None: Stuck())
    monkeypatch.setattr(plugin_main, "build_plugin", lambda *a, **k: FakePlugin())
    monkeypatch.setattr(plugin_main.Logger, "error", classmethod(lambda cls, m: errors.append(m)))
    plugin_main.main(["-port", "1", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"], startup_delay=0)
    assert "could not hand the lights back" in errors[0]


def test_main_ends_when_the_connection_is_refused_before_it_is_watched(monkeypatch):
    import websocket

    monkeypatch.setattr(websocket.WebSocketApp, "run_forever", lambda self: None)
    monkeypatch.setenv(library.SIMULATOR_ENV, "1")
    t = threading.Thread(
        target=plugin_main.main,
        args=(["-port", "1", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"],),
        kwargs={"startup_delay": 0},
        daemon=True,
    )
    t.start()
    t.join(5)
    assert not t.is_alive()


def test_the_plugin_refuses_to_start_with_an_unknown_simulator_value(monkeypatch):
    errors = []
    monkeypatch.setenv(library.SIMULATOR_ENV, "mutli")
    monkeypatch.setattr(plugin_main.Logger, "error", classmethod(lambda cls, m: errors.append(m)))
    monkeypatch.setattr(plugin_main, "Plugin", lambda *a, **k: pytest.fail("connected anyway"))
    with pytest.raises(SystemExit) as e:
        plugin_main.main(["-port", "1", "-pluginUUID", "u", "-registerEvent", "r", "-info", "{}"], startup_delay=0)
    assert e.value.code == 2 and "mutli" in errors[0]


def test_the_self_check_reads_only_and_writes_a_report(monkeypatch, tmp_path):
    import json

    from asus_aura.domain.availability import Availability, Service

    ready = Availability(registered=True, sdk_path="x.dll", sdk_version="3.8.1.0", service=Service.RUNNING)
    report = {"loaded": True, "matches": True, "problems": [], "error": ""}
    monkeypatch.setattr("asus_aura.adapters.aura.system_probe", lambda platform=None: lambda: ready)
    monkeypatch.setattr("asus_aura.adapters.aura.binding_report", lambda a: report)
    out = tmp_path / "check.json"
    with pytest.raises(SystemExit) as e:
        plugin_main.main(["--self-check", str(out)], startup_delay=0)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert e.value.code == 0 and data["binding"] == report and data["availability"]["ok"]
    assert data["availability"]["service"] == "running"
    monkeypatch.setattr("asus_aura.adapters.aura.binding_report", lambda a: dict(report, loaded=False))
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as e:
        plugin_main.main(["--self-check"], startup_delay=0)
    assert e.value.code == 1 and (tmp_path / "self-check.json").exists()
