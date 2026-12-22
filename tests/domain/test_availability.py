from asus_aura.domain.availability import UNSUPPORTED, Availability, Service


def test_ok_reason_and_caption():
    ready = Availability(registered=True, service=Service.RUNNING)
    assert ready.ok and ready.reason == "" and ready.caption == ""
    assert Availability(registered=True).ok  # LightingService could not be asked: worth trying
    assert not UNSUPPORTED.ok and "only on Windows" in UNSUPPORTED.reason and UNSUPPORTED.caption == "WINDOWS ONLY"
    missing = Availability(registered=False)
    assert "not installed" in missing.reason and missing.caption == "NO AURA SDK"
    stopped = Availability(registered=True, service=Service.STOPPED)
    assert not stopped.ok and "not running" in stopped.reason and stopped.caption == "SERVICE OFF"
    gone = Availability(registered=True, service=Service.MISSING)
    assert not gone.ok and "not installed" in gone.reason and gone.caption == "SERVICE OFF"
