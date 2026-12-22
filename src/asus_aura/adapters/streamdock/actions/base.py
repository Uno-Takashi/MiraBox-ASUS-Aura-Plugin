"""What every key and knob shares: following the engine, drawing only what changed, the property inspector's device
list, and the alert when a gesture cannot be done."""

from __future__ import annotations

import threading
from collections.abc import Callable

from ....application.engine import EngineView, LightingEngine
from ....application.use_cases import summaries
from ....domain.devices import ALL
from ....domain.look import Look
from ..runtime.action import Action


class AuraAction(Action):
    """A controller for one placed action: Stream Dock events in, engine calls out, pictures back.

    settings: {"target": "" (every device) | a device id, ...}; subclasses add their own and draw (`url`).
    """

    def __init__(self, action: str, context: str, settings: dict, plugin, engine: LightingEngine):
        super().__init__(action, context, settings, plugin)
        self.engine = engine
        self._image: str | None = None
        self._following = False
        self._show_lock = threading.Lock()  # views arrive on the engine's and the timer's threads

    @property
    def target(self) -> str:
        return str(self.settings.get("target") or ALL)

    def url(self, view: EngineView) -> str:  # pragma: no cover - overridden
        raise NotImplementedError

    # --- lifecycle ---
    def on_appeared(self) -> None:
        self.set_title("")  # the picture carries everything
        self._following = True
        self.engine.subscribe(self.context, self.show, self.plugin.timer)

    def _leave(self) -> None:
        if self._following:
            self._following = False
            self.engine.unsubscribe(self.context)

    def on_will_disappear(self) -> None:
        self._leave()

    def on_delete_action(self, data: dict) -> None:
        self._leave()

    def on_did_receive_settings(self, settings: dict) -> None:
        super().on_did_receive_settings(settings)
        self.show(self.engine.view())

    def show(self, view: EngineView) -> None:
        """Draw and send the picture from the latest view, only when it changed."""
        with self._show_lock:
            url = self.url(self.engine.view())
            if url != self._image:
                self.set_image(url)
                self._image = url

    # --- gestures ---
    def _result(self, ok: bool) -> None:
        if not ok:
            self.show_alert()

    def change(self, change: Callable[[Look], Look]) -> None:
        """A change of the target's look; the alert when it cannot be done (or, later, when it failed)."""
        if not self.engine.change(self.target, change, on_result=self._result):
            self.show_alert()

    # --- the property inspector ---
    def on_send_to_plugin(self, payload: dict) -> None:
        """{"request": "listDevices"}: the devices listed so far (nothing is asked of the SDK).
        {"request": "findDevices"}: list them now (a user gesture: it takes control, as listing needs it).
        Both answer {"devices": [{id, name, label}], "listed": bool, "available": bool, "reason": str, "error": ...}.
        """
        request = payload.get("request")
        if request == "listDevices":
            self._send_devices(self.engine.view())
        elif request == "findDevices" and not self.engine.find_devices(self._send_devices):
            self._send_devices(self.engine.view())

    def _send_devices(self, view: EngineView) -> None:
        devices = [{"id": d.id, "name": d.name, "label": d.label} for d in summaries(view.devices)]
        reason = view.availability.reason if view.availability else ""
        self.send_to_property_inspector(
            {
                "devices": devices,
                "listed": view.listed,
                "available": view.available,
                "reason": reason,
                "error": view.error,
            }  # fmt: skip
        )
