"""End to end: the real plugin process (main.py) against a fake MiraBox Stream Dock.

`scenario` runs on the simulated SDK (ASUS_AURA_SIMULATOR=1): keys and knobs appear, a knob turn takes control and
writes, the effect dial and the keys are pressed, the property inspector finds the devices, the Release key hands
the lights back, and closing the connection ends the process. `status_check` runs with the real, read-only
availability probes of this system (=real-status) and turns nothing: it shows that the frozen exe loads its Windows
probes (on Linux the plugin answers that the SDK exists only on Windows). scripts/exe_smoke.py runs both against
the packaged AsusAura.exe.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "com.unotakashi.asusaura."


def plugin_command(port: int) -> list[str]:
    """How to start the plugin; exe_smoke.py replaces this to start the exe instead."""
    return [sys.executable, "main.py", "-port", str(port), "-pluginUUID", "plugin-uuid", "-registerEvent",
            "registerPlugin", "-info", "{}"]  # fmt: skip


class FakeStreamDock:
    """The WebSocket server side of Stream Dock, for one plugin process."""

    def __init__(self):
        self.received: asyncio.Queue = asyncio.Queue()
        self.connected = asyncio.Event()
        self.ws = None
        self.register = None

    async def handler(self, ws):
        self.ws = ws
        self.register = json.loads(await ws.recv())
        self.connected.set()
        async for message in ws:
            await self.received.put(json.loads(message))

    async def send(self, event, action, context, payload):
        message = {"event": event, "action": PREFIX + action, "context": context, "payload": payload}
        await self.ws.send(json.dumps(message))

    async def expect(self, predicate, timeout=15):
        async with asyncio.timeout(timeout):
            while True:
                message = await self.received.get()
                if predicate(message):
                    return message

    def image(self, context):
        return lambda m: m["event"] == "setImage" and m.get("context") == context

    def answer(self, context, key="devices"):
        return lambda m: m["event"] == "sendToPropertyInspector" and m.get("context") == context and key in m["payload"]


async def run_plugin(command, cwd: Path, simulator: str, steps) -> None:
    dock = FakeStreamDock()
    async with websockets.serve(dock.handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        env = {**os.environ, "ASUS_AURA_SIMULATOR": simulator}
        proc = subprocess.Popen(command(port), cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            async with asyncio.timeout(30):
                await dock.connected.wait()
            assert dock.register == {"event": "registerPlugin", "uuid": "plugin-uuid"}
            await steps(dock)
        finally:
            if dock.ws is not None:
                await dock.ws.close()
            try:
                assert proc.wait(timeout=10) == 0  # it ends by itself once the connection closes
            except subprocess.TimeoutExpired:
                proc.kill()
                raise


async def simulated_steps(dock: FakeStreamDock) -> None:
    await dock.send("willAppear", "brightness", "b", {"settings": {"theme": "rgb"}, "controller": "Knob"})
    await dock.expect(dock.image("b"))
    await dock.send("willAppear", "power", "p", {"settings": {}, "controller": "Keypad"})
    await dock.expect(dock.image("p"))
    await dock.send("willAppear", "effect-dial", "e", {"settings": {}, "controller": "Knob"})
    await dock.expect(dock.image("e"))

    # the property inspector: nothing listed yet, then "find" (takes control) lists the simulated desk
    await dock.send("sendToPlugin", "brightness", "b", {"request": "listDevices"})
    first = (await dock.expect(dock.answer("b")))["payload"]
    assert first["devices"] == [] and not first["listed"] and first["available"]
    await dock.send("sendToPlugin", "brightness", "b", {"request": "findDevices"})
    found = (await dock.expect(dock.answer("b")))["payload"]
    assert [d["label"] for d in found["devices"]] == ["MAINBOARD", "LED STRIP"]

    # turn the knob, browse and apply an effect, switch off with the key
    await dock.send("dialRotate", "brightness", "b", {"ticks": -2})
    await dock.expect(dock.image("b"))
    await dock.send("dialRotate", "effect-dial", "e", {"ticks": 3})
    await dock.expect(dock.image("e"))
    await dock.send("dialUp", "effect-dial", "e", {})
    await dock.expect(dock.image("e"))
    await asyncio.sleep(0.3)  # a few rainbow frames
    await dock.send("keyUp", "power", "p", {"settings": {}})
    await dock.expect(dock.image("p"))

    # a key on one device, then the Release key hands the lights back
    device = found["devices"][0]["id"]
    await dock.send("willAppear", "preset", "s", {"settings": {"target": device, "color": "#b44dff"},
                                                 "controller": "Keypad"})  # fmt: skip
    await dock.expect(dock.image("s"))
    await dock.send("keyUp", "preset", "s", {"settings": {}})
    await dock.send("willAppear", "release", "r", {"settings": {}, "controller": "Keypad"})
    await dock.expect(dock.image("r"))
    await asyncio.sleep(0.3)
    await dock.send("keyUp", "release", "r", {"settings": {}})
    await dock.expect(dock.image("r"))


async def status_steps(dock: FakeStreamDock) -> None:
    """Reads only: a knob appears and the property inspector asks what is known. Nothing is turned or pressed."""
    await dock.send("willAppear", "brightness", "b", {"settings": {}, "controller": "Knob"})
    await dock.expect(dock.image("b"))
    await asyncio.sleep(1.0)  # the availability probe
    await dock.send("sendToPlugin", "brightness", "b", {"request": "listDevices"})
    payload = (await dock.expect(dock.answer("b")))["payload"]
    assert payload["devices"] == [] and not payload["listed"]
    assert "binding missing" not in payload["reason"] and "No module" not in payload["reason"], payload
    if sys.platform != "win32":
        assert "only on Windows" in payload["reason"]
    elif payload["reason"]:
        print(f"note: the Aura SDK here: {payload['reason']}")


def scenario(command=plugin_command, cwd: Path = ROOT) -> None:
    asyncio.run(run_plugin(command, cwd, "1", simulated_steps))


def status_check(command=plugin_command, cwd: Path = ROOT) -> None:
    asyncio.run(run_plugin(command, cwd, "real-status", status_steps))


def test_plugin_end_to_end():
    scenario()


def test_plugin_with_the_real_status_probes_reads_only():
    status_check()
