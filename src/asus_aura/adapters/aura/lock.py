"""The control lock: one program at a time holds the Aura lighting, the Stream Dock plugin or one `asus-aura` run.

Two SDK clients would write over each other, and one's ReleaseControl would hand the lights back while the other
still believes it holds them. So whoever takes control first takes this lock (a named mutex in the logon session on
Windows, `windows_lock.NamedMutex`), and the other is refused with `ControlBusy` until the holder gives control back.
The lock is taken and given back on the SDK worker thread (a mutex belongs to the thread that took it).
"""

from __future__ import annotations

from typing import Protocol

LOCK_NAME = r"Local\com.unotakashi.asusaura.control"
BUSY = (
    "the lighting is held by another program of this plugin (the Stream Dock plugin or another asus-aura): give it "
    "back there first (Back to Armoury Crate, or end that command)"
)
ELEVATED = "(it runs as administrator: end it there, or run this one as administrator too)"


class ControlLock(Protocol):
    hint: str  # why the lock is taken, when that is known ("" otherwise)

    def try_acquire(self) -> bool:
        """Take the lock if it is free (never waits); True when this program now holds it."""

    def release(self) -> None:
        """Give the lock back."""


class NoLock:
    """No lock (where there is no Aura SDK, and for adapters that need none)."""

    hint = ""

    def try_acquire(self) -> bool:
        return True

    def release(self) -> None:
        pass
