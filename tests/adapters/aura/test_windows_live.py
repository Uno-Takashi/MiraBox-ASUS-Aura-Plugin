"""The real Windows side, read only: the availability probes and the static COM binding (Windows only).

Runs on CI's Windows runner and on a developer's machine. It reads the registry and the service control manager,
imports comtypes and the interface declarations, and, where Armoury Crate installed the SDK, compares the
declarations with the installed type library, which it reads as a data file. It never creates an SDK object, never
takes control, and changes no light.
"""

from __future__ import annotations

import sys

import pytest

from asus_aura.domain.availability import Availability, Service

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows only")


def test_the_probes_answer_without_creating_anything():
    from asus_aura.adapters.aura.windows_probe import probe

    a = probe()
    assert isinstance(a, Availability) and a.supported
    assert a.service in set(Service)
    if a.registered:
        assert a.sdk_path.lower().endswith(".dll")


def test_the_binding_loads_and_matches_the_installed_sdk():
    from asus_aura.adapters.aura import aura_api
    from asus_aura.adapters.aura.windows_probe import probe

    declared = aura_api.declared_layout()
    assert [m for m, _ in declared["IAuraSdk2"]] == ["Enumerate", "SwitchMode", "ReleaseControl"]
    assert declared["IAuraSyncDevice"][-1] == ("Apply", "func")
    a = probe()
    if not a.registered:
        pytest.skip("the Aura SDK is not installed here (no Armoury Crate)")
    assert aura_api.layout_mismatches(a.sdk_path) == []


def test_the_named_mutex_admits_one_holder_at_a_time():
    import threading
    import uuid

    from asus_aura.adapters.aura.windows_lock import NamedMutex

    name = rf"Local\asus-aura-test-{uuid.uuid4()}"  # a test mutex of its own, never the plugin's
    first = NamedMutex(name)
    assert first.try_acquire() and first.try_acquire()  # taken once, asked twice
    seen = []

    def other_program():
        m = NamedMutex(name)
        seen.append(m.try_acquire())
        m.release()

    t = threading.Thread(target=other_program)
    t.start()
    t.join()
    assert seen == [False]
    first.release()
    first.release()
    t = threading.Thread(target=other_program)
    t.start()
    t.join()
    assert seen == [False, True]
