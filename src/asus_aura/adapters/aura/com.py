"""The `AuraSdk` port on Windows: ASUS's Aura SDK, COM class `aura.sdk.1`, as IAuraSdk2.

Every COM call runs on one worker thread of its own (COM is initialised there once, multithreaded apartment; the
class is registered with ThreadingModel "Both"), so the engine's thread and the plugin's handlers never touch COM
objects. The interfaces come from `aura_api` (comtypes, static definitions of the six interfaces used), loaded by
the worker on its first call; `load_api` can be replaced, which is how the tests run this module with fake COM
objects on any system.

Each call asks the write gate first (`domain.gate`): only the documented members, `Enumerate(0)`, 24-bit colours on
devices of an allowed type, nothing before `SwitchMode`, and at most one `Apply()` per device every
`gate.MIN_APPLY_INTERVAL` seconds. `availability` does not use COM at all: it reads the registry and the service
control manager (`windows_probe`).
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Callable, Sequence
from typing import Any

from ...domain import gate
from ...domain.availability import UNSUPPORTED, Availability
from ...domain.devices import ALL_TYPES, AuraDevice, RawDevice, identify
from ...domain.errors import AuraError, ControlBusy, ControlFailed, SdkUnavailable
from .lock import BUSY, LOCK_NAME, ControlLock, NoLock


def load_api() -> Any:
    """The comtypes binding (importing comtypes initialises COM for the importing thread: call it on the worker
    only). The worker then calls its `initialize_thread`, which says how many initialisations to undo."""
    from . import aura_api

    return aura_api


def _plain(error: Exception, what: str) -> AuraError:
    """The error as a fresh AuraError of the same kind, carrying its message only (no traceback, cause or context)."""
    if isinstance(error, AuraError):
        return type(error)(str(error))
    return ControlFailed(f"{what}: {error}")


class ComAuraSdk:
    def __init__(
        self,
        load_api: Callable[[], Any] = load_api,
        probe: Callable[[], Availability] = lambda: UNSUPPORTED,
        timeout: float = 5.0,
        list_timeout: float = 20.0,
        clock: Callable[[], float] = time.monotonic,
        lock: ControlLock | None = None,
    ):
        self._load_api = load_api
        self._lock = lock or NoLock()  # taken and given back on the worker thread only
        self._probe = probe
        self.timeout = timeout
        self.list_timeout = list_timeout  # taking control and listing can take seconds on a busy LightingService
        self._clock = clock
        self._jobs: queue.Queue = queue.Queue()
        self._start_lock = threading.Lock()
        self._thread: threading.Thread | None = None
        # worker thread only:
        self._api: Any = None
        self._load_error: Exception | None = None
        self._com_inits = 0  # CoInitializeEx calls the worker owes a CoUninitialize for
        self._sdk: Any = None  # created (ReleaseControl is sent whenever it is, even after a failed SwitchMode)
        self._held = False  # SwitchMode succeeded
        self._locked = False  # this program holds the control lock
        self._handles: dict[str, tuple[Any, Any, int, int]] = {}  # id -> (device, lights, count, type)
        self._lights: dict[str, list[Any]] = {}
        self._applied: dict[str, float] = {}

    # --- the worker thread ---
    def _work(self) -> None:
        try:
            self._api = self._load_api()
            initialize = getattr(self._api, "initialize_thread", None)
            self._com_inits = initialize() if initialize is not None else 0
        except ImportError as e:
            self._load_error = SdkUnavailable(f"Aura SDK binding missing: {e}")
        except Exception as e:
            self._load_error = SdkUnavailable(f"COM is not available: {e}")
        while True:
            job, what, done, box = self._jobs.get()
            try:
                if self._load_error is not None:
                    raise self._load_error
                box.append((True, job()))
            except Exception as e:
                # A message only, built here: the original's traceback holds the job's frames and their COM objects,
                # which must get their last Release() on this thread, not on the caller's.
                box.append((False, _plain(e, what)))
                del e
            del job
            done.set()

    def _call[T](self, job: Callable[[], T], what: str, timeout: float | None = None) -> T:
        """Run `job` on the worker thread; its exceptions come back as message-only AuraErrors (ControlFailed for
        anything but an AuraError), with no traceback that could keep a COM object alive."""
        with self._start_lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._work, name="aura-sdk", daemon=True)
                self._thread.start()
        done, box = threading.Event(), []
        self._jobs.put((job, what, done, box))
        wait = self.timeout if timeout is None else timeout
        if not done.wait(wait):
            raise ControlFailed(f"{what}: the Aura SDK did not answer in {wait:g} s")
        ok, value = box.pop()
        if ok:
            return value
        raise value

    @staticmethod
    def _gate(call: str) -> None:
        gate.require(gate.call_verdict(call))

    def _acquire(self) -> None:
        if self._held:
            return
        if not self._locked:
            try:
                taken = self._lock.try_acquire()
            except OSError as e:
                raise ControlFailed(f"the control lock {LOCK_NAME}: {e}") from None
            if not taken:  # the Stream Dock plugin or another asus-aura holds the lighting
                raise ControlBusy(f"{BUSY} {getattr(self._lock, 'hint', '')}".rstrip())
            self._locked = True
        self._gate(gate.CREATE)
        try:
            sdk = self._api.create_sdk()
        except Exception as e:
            raise SdkUnavailable(f"cannot create {gate.SDK_PROGID}: {e}") from e
        self._sdk = sdk
        self._gate(gate.SWITCH_MODE)
        sdk.SwitchMode()
        self._held = True

    def _list(self) -> list[AuraDevice]:
        gate.require(gate.control_verdict(self._held, gate.ENUMERATE))
        gate.require(gate.enumerate_verdict(ALL_TYPES))
        self._gate(gate.ENUMERATE)
        collection = self._sdk.Enumerate(ALL_TYPES)
        self._gate("IAuraSyncDeviceCollection.Count")
        raws, handles = [], []
        for i in range(collection.Count):
            self._gate("IAuraSyncDeviceCollection.Item")
            device = collection.Item(i)
            for read in ("Name", "Type", "Width", "Height", "Lights"):
                self._gate(f"IAuraSyncDevice.{read}")
            name, device_type = str(device.Name or ""), int(device.Type)
            width, height, lights = int(device.Width), int(device.Height), device.Lights
            self._gate("IAuraRgbLightCollection.Count")
            count = int(lights.Count)
            raws.append(RawDevice(name, device_type, count, width, height))
            handles.append((device, lights, count, device_type))
        kept, _ = identify(raws)  # devices of a type outside the allow-list are left out, never written
        self._handles = {d.id: handles[d.index] for d in kept}
        self._lights = {}  # new objects; the Apply() history stays (device ids are stable), so the floor holds
        return kept

    def _write(self, device: AuraDevice, colors: Sequence[int]) -> None:
        gate.require(gate.control_verdict(self._held, gate.SET_COLOR))
        handle = self._handles.get(device.id)
        if handle is None:
            raise ControlFailed(f"device {device.id} was not listed")
        sdk_device, lights, count, device_type = handle
        gate.require(gate.frame_verdict(device_type, count, colors))
        now = self._clock()
        gate.require(gate.apply_verdict(now, self._applied.get(device.id)))
        items = self._lights.get(device.id)
        if items is None:
            self._gate("IAuraRgbLightCollection.Item")
            items = self._lights[device.id] = [lights.Item(i) for i in range(count)]
        self._gate(gate.SET_COLOR)
        for item, value in zip(items, colors, strict=True):
            item.Color = value
        self._gate(gate.APPLY)
        sdk_device.Apply()
        self._applied[device.id] = now

    def _release(self) -> None:
        sdk = self._sdk
        try:
            if sdk is not None:
                gate.require(gate.release_verdict(0))
                self._gate(gate.RELEASE_CONTROL)
                sdk.ReleaseControl(0)
        finally:
            self._sdk, self._held = None, False
            self._handles, self._lights, self._applied = {}, {}, {}
            if self._locked:  # after ReleaseControl: the next program may take control now
                self._locked = False
                self._lock.release()

    def _abandon(self) -> None:
        self._sdk, self._held = None, False  # the last Release() of every COM object, here on the worker
        self._handles, self._lights, self._applied = {}, {}, {}
        if self._locked:
            self._locked = False
            self._lock.release()
        if self._com_inits:  # as many as were made, or COM stays initialised; none owed, none called
            self._api.uninitialize_thread(self._com_inits)
            self._com_inits = 0
        self._load_error = ControlFailed("the SDK object was dropped (asus-aura --no-release)")

    # --- the port ---
    def availability(self) -> Availability:
        return self._probe()

    def acquire(self) -> None:
        self._call(self._acquire, "SwitchMode", self.list_timeout)

    def devices(self) -> list[AuraDevice]:
        return self._call(self._list, "Enumerate", self.list_timeout)

    def write(self, device: AuraDevice, colors: Sequence[int]) -> None:
        self._call(lambda: self._write(device, colors), f"Apply on {device.name}")

    def abandon(self) -> None:
        self._call(self._abandon, "ending COM", self.list_timeout)

    def release(self) -> None:
        # as long as a take-over may take: the hand-back waits behind a SwitchMode or Enumerate still running
        self._call(self._release, "ReleaseControl", self.list_timeout)
