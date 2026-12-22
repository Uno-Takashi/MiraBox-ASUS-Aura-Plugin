"""The control lock on Windows: a named mutex in the logon session's namespace (Windows only).

`Local\\com.unotakashi.asusaura.control` is held by whichever program of this plugin holds the Aura lighting (the
Stream Dock plugin or one `asus-aura` run, both in the user's session). Take and give it back on the same thread: the
SDK worker of `ComAuraSdk`, which lives as long as the process. A holder that dies leaves the mutex abandoned, and
the next program takes it (WAIT_ABANDONED counts as taken). Left out of coverage (it needs Windows);
tests/adapters/aura/test_windows_live.py runs it there.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from .lock import ELEVATED, LOCK_NAME

WAIT_OBJECT_0 = 0x0
WAIT_ABANDONED = 0x80
ERROR_ACCESS_DENIED = 5


def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.ReleaseMutex.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    return kernel32


class NamedMutex:
    def __init__(self, name: str = LOCK_NAME):
        self.name = name
        self.hint = ""
        self._handle: int | None = None

    def try_acquire(self) -> bool:
        if self._handle is not None:
            return True
        kernel32 = _kernel32()
        handle = kernel32.CreateMutexW(None, False, self.name)
        if not handle:
            error = ctypes.get_last_error()
            if error == ERROR_ACCESS_DENIED:  # created by an elevated program, which holds the lighting
                self.hint = ELEVATED
                return False
            raise OSError(f"cannot open the mutex: error {error}")
        self.hint = ""
        if kernel32.WaitForSingleObject(handle, 0) in (WAIT_OBJECT_0, WAIT_ABANDONED):
            self._handle = handle
            return True
        kernel32.CloseHandle(handle)
        return False

    def release(self) -> None:
        if self._handle is None:
            return
        kernel32 = _kernel32()
        kernel32.ReleaseMutex(self._handle)
        kernel32.CloseHandle(self._handle)
        self._handle = None
