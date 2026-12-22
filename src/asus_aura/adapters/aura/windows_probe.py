"""The read-only availability probes on Windows (Windows only).

- the registration of `aura.sdk.1`: HKCR\\aura.sdk.1\\CLSID must name the documented CLSID, and
  HKCR\\CLSID\\{...}\\InprocServer32 an existing file (AuraSdk_x64.dll);
- that file's version (version.dll);
- the state of Armoury Crate's LightingService (the service control manager, with query rights only).

Nothing is created and nothing is changed. Left out of coverage (it needs Windows); the logic that uses its answers
lives in the domain (`Availability`), and tests/adapters/aura/test_windows_live.py runs it on Windows.
"""

from __future__ import annotations

import ctypes
import os
import winreg
from ctypes import wintypes

from ...domain.availability import SERVICE_NAME, Availability, Service
from ...domain.gate import SDK_CLSID, SDK_PROGID

SC_MANAGER_CONNECT = 0x0001
SERVICE_QUERY_STATUS = 0x0004
SERVICE_RUNNING = 0x4
ERROR_SERVICE_DOES_NOT_EXIST = 1060


class SERVICE_STATUS(ctypes.Structure):
    _fields_ = [(name, wintypes.DWORD) for name in (
        "dwServiceType", "dwCurrentState", "dwControlsAccepted", "dwWin32ExitCode",
        "dwServiceSpecificExitCode", "dwCheckPoint", "dwWaitHint",
    )]  # fmt: skip


class VS_FIXEDFILEINFO(ctypes.Structure):
    _fields_ = [(name, wintypes.DWORD) for name in (
        "dwSignature", "dwStrucVersion", "dwFileVersionMS", "dwFileVersionLS", "dwProductVersionMS",
        "dwProductVersionLS", "dwFileFlagsMask", "dwFileFlags", "dwFileOS", "dwFileType", "dwFileSubtype",
        "dwFileDateMS", "dwFileDateLS",
    )]  # fmt: skip


def _default_value(path: str) -> str:
    with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, path) as key:
        return str(winreg.QueryValueEx(key, "")[0])


def registration() -> tuple[bool, str]:
    """(registered, the in-process server's path)."""
    try:
        clsid = _default_value(rf"{SDK_PROGID}\CLSID")
        if clsid.upper() != SDK_CLSID:
            return False, ""
        path = os.path.expandvars(_default_value(rf"CLSID\{SDK_CLSID}\InprocServer32"))
    except OSError:
        return False, ""
    return os.path.isfile(path), path


def file_version(path: str) -> str:
    """ "3.8.1.0" from the file's version resource ("" when it has none)."""
    version = ctypes.WinDLL("version")
    size = version.GetFileVersionInfoSizeW(path, None)
    if not size:
        return ""
    data = ctypes.create_string_buffer(size)
    if not version.GetFileVersionInfoW(path, 0, size, data):
        return ""
    info, length = ctypes.c_void_p(), wintypes.UINT()
    if not version.VerQueryValueW(data, "\\", ctypes.byref(info), ctypes.byref(length)) or not info.value:
        return ""
    fixed = ctypes.cast(info, ctypes.POINTER(VS_FIXEDFILEINFO)).contents
    ms, ls = fixed.dwFileVersionMS, fixed.dwFileVersionLS
    return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"


def service_state(name: str = SERVICE_NAME) -> Service:
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi32.OpenSCManagerW.restype = wintypes.HANDLE
    advapi32.OpenSCManagerW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
    advapi32.OpenServiceW.restype = wintypes.HANDLE
    advapi32.OpenServiceW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD]
    advapi32.QueryServiceStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(SERVICE_STATUS)]
    advapi32.CloseServiceHandle.argtypes = [wintypes.HANDLE]
    manager = advapi32.OpenSCManagerW(None, None, SC_MANAGER_CONNECT)
    if not manager:
        return Service.UNKNOWN
    try:
        service = advapi32.OpenServiceW(manager, name, SERVICE_QUERY_STATUS)
        if not service:
            missing = ctypes.get_last_error() == ERROR_SERVICE_DOES_NOT_EXIST
            return Service.MISSING if missing else Service.UNKNOWN
        try:
            status = SERVICE_STATUS()
            if not advapi32.QueryServiceStatus(service, ctypes.byref(status)):
                return Service.UNKNOWN
            return Service.RUNNING if status.dwCurrentState == SERVICE_RUNNING else Service.STOPPED
        finally:
            advapi32.CloseServiceHandle(service)
    finally:
        advapi32.CloseServiceHandle(manager)


def probe() -> Availability:
    registered, path = registration()
    try:
        version = file_version(path) if registered else ""
    except OSError:
        version = ""
    return Availability(registered=registered, sdk_path=path, sdk_version=version, service=service_state())
