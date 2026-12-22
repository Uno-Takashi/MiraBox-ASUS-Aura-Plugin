# Integration plan: MiraBox ASUS Aura plugin

**Draft, not yet confirmed by the user** (written 2026-12-22). Unofficial; not affiliated with ASUS or MiraBox.
The defaults below are proposals; the user changes or confirms them.

## Goal

Control the lighting of this PC's ASUS motherboard (ASUSTeK PRIME Z790-P) from Stream Dock keys and knobs:
on/off, colour, brightness and effect, without breaking Armoury Crate. Optionally include the other Aura devices
the SDK lists ("sync").

## Environment

- Device: ASUSTeK PRIME Z790-P, onboard USB "AURA LED Controller" 0B05:19AF. Lighting is owned by Armoury Crate
  6.7.6.0 and its LightingService 3.11.08 (see [feasibility.md](feasibility.md)).
- Interface (proposed): ASUS Aura SDK, COM class `aura.sdk.1` (AuraSdk_x64.dll 3.08.01, installed with Armoury
  Crate).
- Stream Dock device: N4 Pro (E), MiraBox Stream Dock 3.10.206, as used for the sibling plugins. **To confirm.**
- Operating systems: Windows 11 only. The Aura SDK is Windows-only and ASUS has no Aura control on macOS. A
  Windows command-line tool (`cli.py`, like the sibling plugins) is planned for the hardware tests.
- Plugin id: `com.unotakashi.asusaura`; language: Python 3.12 (the skill's default), COM through comtypes (MIT,
  pure Python, bundles with PyInstaller). The SDK object lives on one owner thread, off the WebSocket thread.

## Actions

| UUID suffix | Controller | Shows | Press | Turn | Settings |
|---|---|---|---|---|---|
| `power` | Keypad | Bulb icon: lit in the current colour (on), dim (off), neutral when Armoury Crate is in control | Toggle: off sets every LED of the target to black while holding control; on restores the plugin's last colour and effect | - | target |
| `preset` | Keypad | Drop icon in the preset's colour, marked while it is the active look | Apply the preset (colour, effect, brightness) | - | colour, effect, brightness, target |
| `effect` | Keypad | Effect icon, effect name as the title | Next effect, wrapping around: static, breathing, colour cycle, rainbow | - | effects in the cycle, speed |
| `release` | Keypad | Hand-back arrow; dim when Armoury Crate is already in control | Hand the lighting back to Armoury Crate (`ReleaseControl`) | - | - |
| `brightness` | Knob | Control bar: brightness %, colour swatch, effect name | On / off | Brightness +-5 % (step setting), clamped 0-100 | step, target, theme |
| `hue` | Knob | Control bar: hue, colour swatch | Toggle white / colour (saturation 0 and back) | Hue +-10 degrees, wrapping around the colour wheel (a circle has no ends) | step, theme |
| `effect-dial` | Knob | Control bar: effect name, position dots | Apply the highlighted effect | Browse effects, clamped at both ends (nothing changes until the press) | speed, theme |

Defaults from the skill: act on `keyUp` / `dialUp`; show a change at once, then confirm it.

`target` (default "Mainboard"): the motherboard device types 0x00010000 (onboard) and 0x00011000 (its LED
headers). "All Aura devices" (sync) is a choice for the user (feasibility decision 6).

## Service calls

| Gesture or timer | Call | Read / write | Expected latency |
|---|---|---|---|
| Plugin start, and each control appearing | Check that `aura.sdk.1` is registered (registry read) and LightingService is running (service control manager query) | read | ms |
| First write gesture after start or after a release | Create `aura.sdk.1`, query IAuraSdk2, `SwitchMode()`, `Enumerate(type)` for each allowed type | write (takes control) | unknown; measure in the hardware session |
| Colour, brightness, power, preset | Set `Color` on each LED of the target devices, then `Apply()` per device | write | unknown; ASUS calls `Apply()` slow I/O |
| Software effect running | The same, at most one frame every 60 ms (ASUS's suggestion), only while the plugin holds control | write | -- |
| Release key, plugin exit, fatal error | `ReleaseControl(0)` | write (hands back) | -- |
| Every 10 s while a control is visible | LightingService state (service control manager) | read | ms |

Polling budget: local only, with no quota. One shared poller; nothing is polled while no control is visible.

## Feedback

- While waiting: the new value at once, with a pending marker until `Apply()` returns.
- On failure: `showAlert`, then the last confirmed state.
- Nothing read yet, or Armoury Crate in control: `--` and "RELEASED" (the Armoury Crate profile cannot be read).
- LightingService stopped, class missing, or `SwitchMode` refused: "UNAVAILABLE", dimmed, retried every 10 s.

## Credentials

None. The SDK is a local COM server and needs no key or account. The plugin stores only its Stream Dock
settings.

## Safety

- **Allowed calls** (the domain's write gate checks every one; anything else is refused):
  - create `aura.sdk.1` only;
  - IAuraSdk2 `SwitchMode()`, `Enumerate(type)` with `type` in the allow-list (0x00010000 and 0x00011000 by
    default; other types only when the user enables "all Aura devices"), and `ReleaseControl(0)`;
  - reads: device `Name`, `Type`, `Width`, `Height`, `Lights.Count`;
  - writes: `IAuraRgbLight.Color` with a 24-bit value (0x00BBGGRR), and `IAuraSyncDevice.Apply()`.
- **Never send**:
  - anything on the internal class `asus.aura` (AuraDevelopement): `SetMode`, `SetEnabled`, `Reset`, standby
    effects, the settable `LightCount`, `AURASetPriorityList`, and `IAuraMbHal.SetBiosOnOff` /
    `SetBiosStandbyOnOff`;
  - the undocumented IAuraSdk3 members;
  - any HID or WinUSB traffic to 0B05:19AF, and any SMBus or DRAM access;
  - service control (stop, restart, configure) for Armoury Crate or its services; Windows Dynamic Lighting
    settings; installs of any kind.
- **Control and restore**:
  - `SwitchMode` only on a user gesture: never at start-up, on `willAppear` or from a timer;
  - while the plugin holds control, Armoury Crate's effect is paused;
  - restoring the previous lighting means handing control back with `ReleaseControl(0)`: on the Release key, on
    plugin exit (WebSocket closed, process ending) and on fatal errors. ASUS documents that control is also
    released when the app shuts down properly;
  - nothing is saved to the controller, so a reboot always brings back the Armoury Crate profile.
- **Limits**: fast knob turns are coalesced (the last value wins while a write is in flight); at most one
  `Apply()` per device every 60 ms; one SDK client at a time (the plugin owns it, and the CLI refuses while the
  plugin holds control).
- **Needs the user present**: every real call (even the first `Enumerate`, because it follows `SwitchMode`) and
  installing into Stream Dock.

## First hardware session with the user

1. CLI `list`: create the class, `SwitchMode()`, `Enumerate(0)`. Record the device names, types and LED counts.
   Note what the lights do at `SwitchMode`.
2. CLI `set --color #ff0000 --target mainboard`, then `release`. Check that the Armoury Crate profile returns.
3. Set a colour, then end the CLI process without releasing. Check what LightingService does.
4. Hold control and change lighting in Armoury Crate. See who wins.
5. Run a software effect for one minute. Measure CPU use and smoothness.
6. Record the findings in [feasibility.md](feasibility.md) and adjust this plan.

## Tests

- Tests never touch the real SDK, the controller or Armoury Crate.
- Fakes: an in-memory fake Aura SDK behind the service port (devices, lights, control state, injected failures:
  class missing, `SwitchMode` refused, slow `Apply`), and the skill's fake Stream Dock (`fake-streamdock.mjs`).
  The COM adapter itself runs only in the hardware session.
