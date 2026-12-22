"""The write gate: which Aura SDK calls may ever be made, with which values, and how often.

Every SDK adapter (the COM binding and the simulator) asks the gate before each call, and the gate is the only
place that names them. Allowed, and nothing else:

- create the documented class `aura.sdk.1` (CLSID {05921124-5057-483E-A037-E9497B523590}) as IAuraSdk2;
- IAuraSdk2: `SwitchMode()` (take control), `Enumerate(0)` (list every device), `ReleaseControl(0)` (hand control
  back to Armoury Crate);
- reads: the collections' `Count` and `Item(i)`, a device's `Name`, `Type`, `Width`, `Height` and `Lights`;
- writes: `IAuraRgbLight.Color` with a 24-bit value (0x00BBGGRR) and `IAuraSyncDevice.Apply()`, only on a device of
  a type in `devices.DEVICE_TYPES`, only while control is held, and at most one `Apply()` per device every
  `MIN_APPLY_INTERVAL` seconds (the engine paces writes at `FRAME_INTERVAL`).

Never: the internal class `asus.aura` (AuraDevelopement) or any of its members (hardware modes, `SetEnabled`,
`Reset`, standby effects, the settable `LightCount`, `AURASetPriorityList`, and `IAuraMbHal.SetBiosOnOff` /
`SetBiosStandbyOnOff`, which change firmware settings), the undocumented IAuraSdk3 members, `Red` / `Green` /
`Blue` puts (the colour goes through `Color` only), and any USB, HID, WinUSB or SMBus access. See AGENTS.md and
docs/protocol.md.
"""

from __future__ import annotations

from collections.abc import Sequence

from .devices import ALL_TYPES, type_allowed
from .errors import GateRefused

SDK_PROGID = "aura.sdk.1"
SDK_CLSID = "{05921124-5057-483E-A037-E9497B523590}"
CREATE = "create aura.sdk.1"
SWITCH_MODE = "IAuraSdk2.SwitchMode"
ENUMERATE = "IAuraSdk2.Enumerate"
RELEASE_CONTROL = "IAuraSdk2.ReleaseControl"
SET_COLOR = "IAuraRgbLight.Color.put"
APPLY = "IAuraSyncDevice.Apply"

READS: frozenset[str] = frozenset(
    {
        "IAuraSyncDeviceCollection.Count",
        "IAuraSyncDeviceCollection.Item",
        "IAuraSyncDevice.Name",
        "IAuraSyncDevice.Type",
        "IAuraSyncDevice.Width",
        "IAuraSyncDevice.Height",
        "IAuraSyncDevice.Lights",
        "IAuraRgbLightCollection.Count",
        "IAuraRgbLightCollection.Item",
    }
)
WRITES: frozenset[str] = frozenset({SWITCH_MODE, RELEASE_CONTROL, SET_COLOR, APPLY})
ALLOWED_CALLS: frozenset[str] = frozenset({CREATE, ENUMERATE}) | READS | WRITES

# Named so that a reviewer sees them refused; anything not in ALLOWED_CALLS is refused anyway.
NEVER: frozenset[str] = frozenset(
    {
        "create asus.aura",
        "IAuraDevelopement.GetAllDevices",
        "IAuraDevice.SetMode",
        "IAuraDevice.SetLightColor",
        "IAuraDevice.LightCount.put",
        "IAuraMotherboard.SetEnabled",
        "IAuraMotherboard.Reset",
        "IAuraMotherboard.SetStandbyMode",
        "IAuraMotherboard.ApplyStandby",
        "IAuraMbHal.SetBiosOnOff",
        "IAuraMbHal.SetBiosStandbyOnOff",
        "IAuraDevelopement3.AURASetPriorityList",
        "IAuraSdk3.RequireTokenByType",
        "IAuraSdk3.RequireDeviceControlState",
        "IAuraRgbLight.Red.put",
        "IAuraRgbLight.Green.put",
        "IAuraRgbLight.Blue.put",
    }
)

FRAME_INTERVAL = 0.06  # the pace of writes and effect frames (ASUS: update about every 60 ms)
MIN_APPLY_INTERVAL = 0.03  # the hard floor between two Apply() calls on one device, enforced by every adapter
COLOR_MAX = 0xFFFFFF


def call_verdict(call: str) -> str | None:
    """None if this SDK call may be made, else why not."""
    if call in ALLOWED_CALLS:
        return None
    if call in NEVER:
        return f"{call} is never called (see AGENTS.md)"
    return f"{call} is not an allowed Aura SDK call"


def enumerate_verdict(device_type: int) -> str | None:
    if device_type != ALL_TYPES:
        return f"Enumerate(0x{device_type:08x}): only Enumerate(0) is called (the types are filtered after)"
    return None


def release_verdict(reserve: int) -> str | None:
    return None if reserve == 0 else f"ReleaseControl({reserve}): the reserved argument must be 0"


def control_verdict(held: bool, call: str) -> str | None:
    """Listing and writing need control (SwitchMode first, as ASUS documents); taking it twice is not needed."""
    if call in (ENUMERATE, SET_COLOR, APPLY) and not held:
        return f"{call} before SwitchMode: control is not held"
    return None


def device_verdict(device_type: int) -> str | None:
    if not type_allowed(device_type):
        return f"device type 0x{device_type:08x} is not in the allow-list"
    return None


def color_verdict(value: int) -> str | None:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= COLOR_MAX:
        return f"colour value {value!r} is not 0x000000..0xFFFFFF"
    return None


def frame_verdict(device_type: int, lights: int, colors: Sequence[int]) -> str | None:
    """A whole frame for one device: an allowed type, one valid colour per LED."""
    return (
        device_verdict(device_type)
        or (None if len(colors) == lights else f"{len(colors)} colours for {lights} LEDs")
        or next((v for v in (color_verdict(c) for c in colors) if v), None)
    )


def apply_verdict(now: float, last: float | None, minimum: float = MIN_APPLY_INTERVAL) -> str | None:
    """None if a device may be applied at `now` (seconds) after its last Apply() at `last`."""
    if last is not None and now - last < minimum:
        return f"Apply() {now - last:.3f} s after the last one (at least {minimum} s)"
    return None


def require(verdict: str | None) -> None:
    """Raise GateRefused when a verdict refuses."""
    if verdict is not None:
        raise GateRefused(verdict)
