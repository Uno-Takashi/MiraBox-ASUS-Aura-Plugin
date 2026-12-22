# Integration plan: MiraBox ASUS Aura plugin

Confirmed by the user on 2026-12-22 (decisions in [feasibility.md](feasibility.md#decisions)). Unofficial; not
affiliated with ASUS or MiraBox. This plan was drafted in phase 1 and updated to what was built.

## Goal

Control the lighting of the ASUS Aura devices of this PC (an ASUSTeK PRIME Z790-P and whatever else the Aura SDK
lists) from Stream Dock keys and knobs: on / off, colour, brightness and effect, without breaking Armoury Crate.

## Environment

- Devices: whatever ASUS's Aura SDK lists (motherboard, its LED headers, DRAM, ...), owned by Armoury Crate 6.7.6.0
  and its LightingService 3.11.08.
- Interface: ASUS Aura SDK, COM class `aura.sdk.1` (AuraSdk_x64.dll 3.08.01, installed with Armoury Crate), only.
- Stream Dock device: N4 Pro (E), MiraBox Stream Dock 3.10.206, as used for the sibling plugins (to confirm in the
  hardware session).
- Operating systems: Windows 10 / 11 only (no Aura SDK on macOS; no Stream Dock on Linux). The command line
  `asus-aura.exe` is Windows-only too; on other systems it runs only the simulator.
- Plugin id: `com.unotakashi.asusaura`; Python 3.12, websocket-client, Pillow, comtypes, PyInstaller.

## Actions

| UUID suffix | Controller | Shows | Press | Turn | Settings |
|---|---|---|---|---|---|
| `power` | Keypad | bulb lit / dark, `ON` / `OFF`; `RELEASED` while Armoury Crate has the lights | on / off (off: every LED black while holding control) | - | target |
| `preset` | Keypad | drop, the caption | show the preset | - | target, colour, effect, brightness, speed, caption |
| `effect` | Keypad | the effect's icon and name | next effect, wrapping (static, breathing, colour cycle, rainbow) | - | target, speed |
| `release` | Keypad | arrow back; dim when Armoury Crate has the lights | `ReleaseControl(0)` | - | - |
| `brightness` | Knob | brightness %, swatch, effect | on / off | +- step (1, 5, 10 %), clamped 0..100 | target, step, theme |
| `hue` | Knob | hue on a colour bar, swatch | white and back | +- step (5, 10, 15, 30 degrees), wrapping round the colour wheel | target, step, theme |
| `effect-dial` | Knob | effect name, one dot per effect | show the effect shown | browse, clamped at both ends | target, speed, theme |

`target`: "" (every device the SDK lists, the default) or one device id (found with the settings' find button,
which takes control, or after the first gesture). Keys act on `keyUp`, knobs on `dialUp`; a change shows at once,
marked pending until written.

## Service calls

| Gesture or timer | Call | Read / write | Expected latency |
|---|---|---|---|
| Every 10 s while a control is visible | availability: registry and LightingService's state (no COM) | read | ms |
| First gesture after start, a release or a failure | create `aura.sdk.1` as IAuraSdk2, `SwitchMode()`, `Enumerate(0)` and the device reads | write (takes control) | unknown; to measure |
| A change | `IAuraRgbLight.Color` per LED, then `Apply()`, for the devices whose look changed | write | unknown; ASUS calls `Apply()` slow I/O |
| An effect running | the same every 60 ms per device, while control is held | write | |
| Release key, plugin exit, failure | `ReleaseControl(0)` | write (hands back) | |

No quota: everything is local. One engine writes for every action; identical frames are not rewritten.

## Feedback

- While waiting: the new value at once, with a dot until written.
- On failure: `showAlert`; `ERROR` after a failed take or write (control handed back; the next gesture retries).
- Armoury Crate has the lights (also before the first gesture): `--`, `RELEASED`.
- SDK unavailable: dimmed, `SERVICE OFF` / `NO AURA SDK` / `WINDOWS ONLY`, gestures refused.
- A target that names no listed device: `SET UP`.

## Credentials

None.

## Safety

- Allowed calls (the domain's write gate, `src/asus_aura/domain/gate.py`, checks each one in every adapter): create
  `aura.sdk.1`; `SwitchMode()`; `Enumerate(0)`; the device and light reads; `IAuraRgbLight.Color` with a 24-bit value
  on a device of a documented type; `Apply()` (at most one per device every 30 ms, paced at 60 ms);
  `ReleaseControl(0)`.
- Never: the internal class `asus.aura` and its members (hardware modes, `SetEnabled`, `Reset`, standby effects,
  `LightCount` put, `AURASetPriorityList`, `SetBiosOnOff` / `SetBiosStandbyOnOff`), the IAuraSdk3 members, the
  `Red` / `Green` / `Blue` puts, the Game SDK REST server, OpenRGB, USB / HID / WinUSB / SMBus, service control of
  Armoury Crate, installs.
- Control only on a user gesture; handed back on Release, on exit and on failures; nothing saved to the hardware.
- Needs the owner present: every real call that takes control, and installing into Stream Dock
  ([hardware-test.md](hardware-test.md)).

## Tests

- Tests never create the SDK object. Fakes: an in-memory `AuraSdk` (application tests), the simulator with the gate
  and the documented call order (adapter, CLI and end-to-end tests), fake COM objects that record every member
  touched (COM adapter), and a fake MiraBox Stream Dock (end-to-end, also against the frozen exe).
- Windows only, reads only: the availability probes and the comtypes declarations against the installed type
  library.
