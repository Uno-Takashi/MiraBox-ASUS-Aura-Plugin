"""The COM adapter (adapters/aura/com.py) on fake COM objects: every member it touches is recorded, so the tests
show that it uses only the documented, allowed SDK members, in the documented order, through the gate."""

from __future__ import annotations

import threading

import pytest

from asus_aura.adapters.aura.com import ComAuraSdk
from asus_aura.domain.errors import ControlFailed, GateRefused, SdkUnavailable
from tests.factories import READY

# The SDK members the plugin may touch (domain.gate names them as Interface.Member).
ALLOWED_MEMBERS = {"SwitchMode", "Enumerate", "ReleaseControl", "Count", "Item", "Name", "Type", "Width", "Height",
                   "Lights", "Color", "Apply"}  # fmt: skip


class Recorder:
    """A fake COM object: records every attribute read, set and call."""

    def __init__(self, log: list, label: str, **attrs):
        object.__setattr__(self, "_log", log)
        object.__setattr__(self, "_label", label)
        object.__setattr__(self, "_attrs", attrs)

    def __getattr__(self, name):
        self._log.append((self._label, "get", name))
        value = self._attrs[name]
        return value

    def __setattr__(self, name, value):
        self._log.append((self._label, "set", name, value))
        self._attrs[name] = value


def fake_api(devices: list[tuple[str, int, int]], log: list, fail: dict | None = None, com: list | None = None):
    """A fake aura_api module whose create_sdk() returns an IAuraSdk2 over `devices` (name, type, LEDs); `com`
    records the COM initialisations (two per thread, as importing comtypes on the worker makes one)."""
    fail = fail or {}
    com = [] if com is None else com

    def lights_of(n: int, label: str):
        items = [Recorder(log, f"{label}.light{i}", Color=0) for i in range(n)]
        return Recorder(log, f"{label}.lights", Count=n, Item=lambda i: items[i])

    def device(i: int, name: str, kind: int, n: int):
        def apply():
            log.append((f"dev{i}", "call", "Apply"))
            if "apply" in fail:
                raise fail["apply"]

        return Recorder(log, f"dev{i}", Name=name, Type=kind, Width=n, Height=1, Lights=lights_of(n, f"dev{i}"),
                        Apply=apply)  # fmt: skip

    made = [device(i, *d) for i, d in enumerate(devices)]
    collection = Recorder(log, "collection", Count=len(made), Item=lambda i: made[i])

    def switch():
        log.append(("sdk", "call", "SwitchMode"))
        if "switch" in fail:
            raise fail["switch"]

    def enumerate_(kind):
        log.append(("sdk", "call", "Enumerate", kind))
        return collection

    def release(reserve):
        log.append(("sdk", "call", "ReleaseControl", reserve))

    class Api:
        @staticmethod
        def create_sdk():
            log.append(("api", "create_sdk"))
            if "create" in fail:
                raise fail["create"]
            return Recorder(log, "sdk", SwitchMode=switch, Enumerate=enumerate_, ReleaseControl=release)

        @staticmethod
        def initialize_thread():
            com.append(threading.current_thread().name)  # like importing comtypes on the worker, then CoInitializeEx
            return 2

        @staticmethod
        def uninitialize_thread(count=1):
            log.append(("api", "uninitialize", count, threading.current_thread().name))

    return Api()


DESK = [("AURA Mainboard", 0x00010000, 3), ("Future", 0x00F00000, 2), ("AURA DRAM", 0x00070000, 2)]


def make(log, fail=None, clock=None, **kw):
    times = iter([float(i) for i in range(1000)])
    return ComAuraSdk(load_api=lambda: fake_api(DESK, log, fail), probe=lambda: READY,
                      clock=clock or (lambda: next(times)), **kw)  # fmt: skip


def members(log):
    return {entry[2] for entry in log if entry[0] not in ("api",)}


def test_the_documented_sequence_through_allowed_members_only():
    log = []
    sdk = make(log)
    assert sdk.availability() == READY and log == []  # no COM for the availability
    sdk.acquire()
    sdk.acquire()  # once
    devices = sdk.devices()
    assert [d.id for d in devices] == [
        "00010000-aura-mainboard-1",
        "00070000-aura-dram-1",
    ]  # the unknown type is left out
    sdk.write(devices[0], [0x0000FF, 0x00FF00, 0xFF0000])
    sdk.write(devices[0], [0, 0, 0])  # the lights are kept from the first write
    sdk.release()
    sdk.release()  # nothing held
    assert members(log) <= ALLOWED_MEMBERS
    calls = [e for e in log if e[1] in ("call", "create_sdk")]
    assert calls[0] == ("api", "create_sdk") and calls[1] == ("sdk", "call", "SwitchMode")
    assert ("sdk", "call", "Enumerate", 0) in calls and calls[-1] == ("sdk", "call", "ReleaseControl", 0)
    colors = [e[3] for e in log if e[1] == "set"]
    assert colors == [0x0000FF, 0x00FF00, 0xFF0000, 0, 0, 0]
    assert sum(1 for e in log if e == ("dev0", "call", "Apply")) == 2
    unknown = [e for e in log if e[0].startswith("dev1")]  # the device of an unknown type: read, never written
    assert {e[1] for e in unknown} == {"get"} and {e[2] for e in unknown} == {"Name", "Type", "Width", "Height",
                                                                            "Lights", "Count"}  # fmt: skip


def test_nothing_is_listed_or_written_before_control_or_against_the_gate():
    log = []
    sdk = make(log)
    with pytest.raises(GateRefused, match="SwitchMode"):
        sdk.devices()
    sdk.acquire()
    [board, dram] = sdk.devices()
    with pytest.raises(GateRefused, match="colours for"):
        sdk.write(board, [0])
    with pytest.raises(GateRefused, match="0x"):
        sdk.write(board, [0, 0, 0x1000000])
    from dataclasses import replace

    with pytest.raises(ControlFailed, match="was not listed"):
        sdk.write(replace(board, id="other"), [0, 0, 0])
    assert not [e for e in log if e[1] == "set"]


def test_apply_is_never_faster_than_the_hard_floor():
    log = []
    sdk = make(log, clock=lambda: 5.0)
    sdk.acquire()
    [board, _] = sdk.devices()
    sdk.write(board, [0, 0, 0])
    with pytest.raises(GateRefused, match="Apply"):
        sdk.write(board, [1, 1, 1])


def test_failures_become_aura_errors():
    with pytest.raises(SdkUnavailable, match="cannot create aura.sdk.1"):
        make([], fail={"create": OSError("class not registered")}).acquire()
    with pytest.raises(ControlFailed, match="SwitchMode: refused"):
        make([], fail={"switch": OSError("refused")}).acquire()
    sdk = make([], fail={"apply": OSError("busy")})
    sdk.acquire()
    [board, _] = sdk.devices()
    with pytest.raises(ControlFailed, match="Apply on AURA Mainboard: busy"):
        sdk.write(board, [0, 0, 0])


def test_a_missing_binding_or_com_is_reported_on_every_call():
    def missing():
        raise ImportError("No module named 'comtypes'")

    sdk = ComAuraSdk(load_api=missing)
    with pytest.raises(SdkUnavailable, match="binding missing"):
        sdk.acquire()
    with pytest.raises(SdkUnavailable, match="binding missing"):
        sdk.release()

    def broken():
        raise OSError("CoInitializeEx failed")

    with pytest.raises(SdkUnavailable, match="COM is not available"):
        ComAuraSdk(load_api=broken).acquire()


def test_a_call_that_hangs_times_out():
    gate_open = threading.Event()
    log = []
    api = fake_api(DESK, log)

    class Slow:
        @staticmethod
        def create_sdk():
            gate_open.wait(5)
            return api.create_sdk()

    sdk = ComAuraSdk(load_api=lambda: Slow(), list_timeout=0.05)
    with pytest.raises(ControlFailed, match="did not answer"):
        sdk.acquire()
    gate_open.set()


def test_every_call_runs_on_one_worker_thread():
    threads = set()
    log = []
    api = fake_api(DESK, log)

    class Api:
        @staticmethod
        def create_sdk():
            threads.add(threading.current_thread().name)
            return api.create_sdk()

    sdk = ComAuraSdk(load_api=lambda: Api())
    sdk.acquire()
    assert threads == {"aura-sdk"} and threading.current_thread().name != "aura-sdk"


def test_a_failed_switch_mode_is_still_handed_back_and_allows_no_write():
    log = []
    sdk = make(log, fail={"switch": OSError("refused")})
    with pytest.raises(ControlFailed):
        sdk.acquire()
    with pytest.raises(GateRefused, match="SwitchMode"):
        sdk.devices()
    sdk.release()
    assert log[-1] == ("sdk", "call", "ReleaseControl", 0)


class FakeLock:
    """The control lock port: free or held by another program; records on which thread it is used."""

    def __init__(self, free: bool = True, hint: str = "", error: OSError | None = None):
        self.free = free
        self.hint = hint
        self.error = error
        self.held = False
        self.threads: list[str] = []

    def try_acquire(self):
        self.threads.append(threading.current_thread().name)
        if self.error is not None:
            raise self.error
        if not self.free:
            return False
        self.held = True
        return True

    def release(self):
        self.threads.append(threading.current_thread().name)
        self.held = False


def test_the_control_lock_is_held_from_before_creating_until_after_release_control():
    from asus_aura.adapters.aura.lock import NoLock

    log, lock = [], FakeLock()
    sdk = make(log, lock=lock)
    sdk.acquire()
    assert lock.held and log[0] == ("api", "create_sdk")
    sdk.release()
    assert not lock.held and log[-1] == ("sdk", "call", "ReleaseControl", 0)
    assert set(lock.threads) == {"aura-sdk"}  # a mutex belongs to the thread that took it
    assert NoLock().try_acquire() and NoLock().release() is None


def test_busy_when_another_program_holds_the_lighting():
    from asus_aura.domain.errors import ControlBusy

    log = []
    sdk = make(log, lock=FakeLock(free=False))
    with pytest.raises(ControlBusy, match="another program of this plugin"):
        sdk.acquire()
    assert log == []  # nothing created, nothing called
    sdk.release()  # nothing to give back
    assert log == []


def test_the_lock_is_given_back_when_creating_fails():
    log, lock = [], FakeLock()
    sdk = make(log, fail={"create": OSError("class not registered")}, lock=lock)
    with pytest.raises(SdkUnavailable):
        sdk.acquire()
    assert lock.held
    sdk.release()
    assert not lock.held


def test_taking_the_lock_once_per_hold():
    log, lock = [], FakeLock()
    sdk = make(log, fail={"switch": OSError("refused")}, lock=lock)
    with pytest.raises(ControlFailed):
        sdk.acquire()
    with pytest.raises(ControlFailed):
        sdk.acquire()  # tries again while still holding the lock: not taken twice
    assert lock.threads.count("aura-sdk") == 1
    sdk.release()


def test_the_hand_back_waits_behind_a_call_that_timed_out():
    """A SwitchMode that outlasts its timeout keeps the worker busy; release() queues behind it and still sends
    ReleaseControl once SwitchMode returns."""
    log, gate_open = [], threading.Event()
    api = fake_api(DESK, log)

    class Slow:
        @staticmethod
        def create_sdk():
            sdk = api.create_sdk()
            object.__getattribute__(sdk, "_attrs")["SwitchMode"] = lambda: (gate_open.wait(5), log.append("done"))
            return sdk

    sdk = ComAuraSdk(load_api=lambda: Slow(), list_timeout=0.05)
    with pytest.raises(ControlFailed, match="did not answer"):
        sdk.acquire()
    threading.Timer(0.03, gate_open.set).start()
    sdk.list_timeout = 2.0
    sdk.release()
    release_control = ("sdk", "call", "ReleaseControl", 0)
    assert log[-1] == release_control and log.index("done") < log.index(release_control)


def test_com_objects_are_freed_on_the_worker_even_after_a_failure():
    import gc

    freed: list[tuple[str, str]] = []

    class Com:
        def __del__(self):
            freed.append((type(self).__name__, threading.current_thread().name))

    class Light(Com):
        Color = 0

    class Lights(Com):
        Count = 2

        def Item(self, i):
            return Light()

    class Device(Com):
        Name, Type, Width, Height = "AURA Mainboard", 0x00010000, 0, 0

        def __init__(self):
            self.Lights = Lights()

        def Apply(self):
            raise OSError("Apply failed (fake HRESULT)")

    class Collection(Com):
        Count = 1

        def Item(self, i):
            return Device()

    class Sdk(Com):
        def SwitchMode(self):
            pass

        def Enumerate(self, t):
            return Collection()

        def ReleaseControl(self, r):
            pass

    class Api:
        create_sdk = Sdk

    sdk = ComAuraSdk(load_api=lambda: Api())
    sdk.acquire()
    [board] = sdk.devices()
    with pytest.raises(ControlFailed, match="Apply failed") as failure:
        sdk.write(board, [0, 0])
    assert failure.value.__cause__ is None and failure.value.__context__ is None
    del failure
    sdk.release()
    gc.collect()
    assert freed and {thread for _, thread in freed} == {"aura-sdk"}


def test_abandon_drops_everything_on_the_worker_without_release_control():
    log, lock = [], FakeLock()
    sdk = make(log, lock=lock)
    sdk.acquire()
    sdk.devices()
    sdk.abandon()
    assert ("sdk", "call", "ReleaseControl", 0) not in log and log[-1] == ("api", "uninitialize", 2, "aura-sdk")
    assert not lock.held
    with pytest.raises(ControlFailed, match="dropped"):
        sdk.acquire()  # COM has ended on the worker: nothing more


def test_abandon_before_anything_was_taken_only_ends_com():
    log = []
    sdk = make(log)
    sdk.abandon()
    assert log == [("api", "uninitialize", 2, "aura-sdk")]  # both initialisations undone


def test_every_com_initialisation_is_undone_and_a_simple_binding_needs_none():
    log, com = [], []
    sdk = ComAuraSdk(load_api=lambda: fake_api(DESK, log, com=com))
    sdk.acquire()
    sdk.abandon()
    assert com == ["aura-sdk"] and log[-1] == ("api", "uninitialize", 2, "aura-sdk")

    class Bare:  # a binding without initialize_thread owes nothing
        create_sdk = staticmethod(fake_api(DESK, []).create_sdk)

        @staticmethod
        def uninitialize_thread(count=1):
            log.append(("bare", count))

    bare = ComAuraSdk(load_api=lambda: Bare())
    bare.acquire()
    bare.abandon()
    assert ("bare", 0) not in log and log[-1] == ("api", "uninitialize", 2, "aura-sdk")  # nothing owed: not called


def test_an_elevated_holder_reads_as_busy_and_lock_errors_name_the_lock():
    from asus_aura.adapters.aura.lock import ELEVATED
    from asus_aura.domain.errors import ControlBusy

    log = []
    elevated = make(log, lock=FakeLock(free=False, hint=ELEVATED))
    with pytest.raises(ControlBusy, match="as administrator"):
        elevated.acquire()
    broken = make(log, lock=FakeLock(error=OSError("cannot open the mutex: error 6")))
    with pytest.raises(ControlFailed, match=r"the control lock Local\\com\.unotakashi\.asusaura\.control: cannot") as e:
        broken.acquire()
    assert not isinstance(e.value, ControlBusy) and "SwitchMode" not in str(e.value) and log == []


def test_listing_again_keeps_the_apply_floor():
    log = []
    sdk = make(log, clock=lambda: 5.0)
    sdk.acquire()
    [board, _] = sdk.devices()
    sdk.write(board, [0, 0, 0])
    sdk.devices()  # the find button while control is held
    with pytest.raises(GateRefused, match="Apply"):
        sdk.write(board, [1, 1, 1])
