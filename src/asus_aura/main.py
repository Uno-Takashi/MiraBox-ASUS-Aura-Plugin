"""The composition root of the MiraBox Stream Dock plugin: wires the concrete adapters into the application.

Stream Dock starts the plugin as:

AsusAura.exe -port <port> -pluginUUID <uuid> -registerEvent <event> -info <json>

The SDK is the system's (COM on Windows), or a simulated one when ASUS_AURA_SIMULATOR names a scenario (see
`library`); with a value that is neither a scenario nor off, the plugin logs it and does not start rather than touch
the real lights. When the connection to Stream Dock ends (Stream Dock quits or restarts the plugin), the engine
hands the lights back to Armoury Crate before the process ends.

AsusAura.exe --self-check <file.json> writes a read-only check of the build instead (the availability probes and the
COM binding with its layout against the installed SDK; nothing is created): scripts/exe_smoke.py uses it, since the
packaged plugin has no console.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from dataclasses import asdict
from pathlib import Path

from .adapters.streamdock.actions import action_factory
from .adapters.streamdock.runtime.logger import Logger
from .adapters.streamdock.runtime.plugin import Plugin
from .application.engine import LightingEngine, start_thread
from .application.ports import AuraSdk
from .library import SimulatorSetting, default_sdk


def build_engine(sdk: AuraSdk | None = None) -> LightingEngine:
    return LightingEngine(sdk or default_sdk(), run_in_background=start_thread, log=Logger)


def build_plugin(
    port: int, plugin_uuid: str, register_event: str, engine: LightingEngine, connect: bool = True
) -> Plugin:
    """The plugin with everything wired: the engine -> the key and knob controllers -> the runtime."""
    return Plugin(port, plugin_uuid, register_event, action_factory(engine), connect=connect)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ASUS Aura Plugin for MiraBox Stream Dock")
    parser.add_argument("-port", type=int, required=True, help="Stream Dock's WebSocket port")
    parser.add_argument("-pluginUUID", required=True, help="the plugin's id for this session")
    parser.add_argument("-registerEvent", required=True, help="the event that registers the plugin")
    parser.add_argument("-info", required=True, help="Stream Dock and device information (JSON)")
    return parser.parse_args(argv)


def self_check(path: str) -> int:
    """Write the read-only check of this build to `path` (JSON); 0 when the binding loaded."""
    from .adapters.aura import binding_report, system_probe

    availability = system_probe()()
    binding = binding_report(availability)
    report = {"availability": asdict(availability) | {"ok": availability.ok}, "binding": binding}
    Path(path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return 0 if binding["loaded"] else 1


def main(argv: Sequence[str] | None = None, startup_delay: float = 1.0) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--self-check"]:
        raise SystemExit(self_check(argv[1] if len(argv) > 1 else "self-check.json"))
    args = parse_args(argv)
    Logger.info("plugin start")
    time.sleep(startup_delay)  # as the SDK does: give Stream Dock a moment before connecting
    try:
        engine = build_engine()
    except SimulatorSetting as e:
        Logger.error(f"not starting: {e}")
        raise SystemExit(2) from e
    try:
        plugin = build_plugin(args.port, args.pluginUUID, args.registerEvent, engine)
        plugin.stopped.wait()  # set by the runtime however the connection ends, even before this line runs
    finally:
        if not engine.close(timeout=30.0):  # longer than the SDK adapter waits behind a stuck call (20 s)
            Logger.error("could not hand the lights back to Armoury Crate in time")
    Logger.info("plugin stopped")
