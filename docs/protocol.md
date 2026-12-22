# Aura SDK reference

Everything the plugin, the command line and the library ask of ASUS's Aura SDK, how, where it comes from and what
was verified. Every call in the code is listed here and named in `src/asus_aura/domain/gate.py`; add new ones in the
same change (with a source, simulator support, tests and a try on real hardware with the user present).

## Sources

| Source | What it covers | Licence / terms | Checked |
|---|---|---|---|
| [ASUS Aura SDK v3.1 developer guide](https://www.asus.com/microsite/aurareadydevportal/index.html) | the class, IAuraSdk / IAuraSdk2, IAuraSyncDevice, IAuraRgbLight, the device types, the colour format | no licence or developer agreement published | 2026-12-22 |
| [IAuraSdk](https://www.asus.com/microsite/aurareadydevportal/interface_aura_service_lib_1_1_i_aura_sdk.html) | `SwitchMode` ("should be called once before all further AURA SDK operations"; released implicitly when the application shuts down properly, since 1.02.01), `Enumerate` and the type ids | as above | 2026-12-22 |
| [IAuraSdk2](https://www.asus.com/microsite/aurareadydevportal/interface_aura_service_lib_1_1_i_aura_sdk2.html) | `ReleaseControl(0)`: "release control of all Aura devices; the LED effects ... set to default effect" | as above | 2026-12-22 |
| [Installation](https://www.asus.com/microsite/aurareadydevportal/installation.html) | from 3.02.04 the SDK ships "as part of Lighting Service library" | as above | 2026-12-22 |
| [Tips](https://www.asus.com/microsite/aurareadydevportal/tips.html) | `Apply()` is slow I/O; update about every 60 ms | as above | 2026-12-22 |
| The type library of `C:\Program Files\ASUS\AuraSDK\AuraSdk_x64.dll` 3.08.01, read as a data file on this PC | the vtable slots, member ids and parameter flags of the six interfaces used, and the internal members never used | ASUS's | 2026-12-22 |

## Connection

- In-process COM: `CoCreateInstance(CLSID {05921124-5057-483E-A037-E9497B523590}, CLSCTX_INPROC_SERVER)` for
  IAuraSdk2 (ProgID `aura.sdk.1`; the version-free `aura.sdk` points to it). The server is `AuraSdk_x64.dll`,
  registered with ThreadingModel "Both"; it talks to LightingService. Nothing is redistributed: the plugin calls the
  SDK Armoury Crate installed.
- One worker thread owns every COM object (`aura-sdk`, multithreaded apartment, `adapters/aura/com.py`). Timeouts:
  5 s for a write; 20 s for taking control, listing and the hand-back (which waits behind a call still running,
  so a SwitchMode that outlasted its timeout is still handed back).
- One program at a time: before creating the class, the SDK worker takes a named mutex in the logon session
  (`Local\com.unotakashi.asusaura.control`, `adapters/aura/windows_lock.py`) and gives it back after
  `ReleaseControl`. While the Stream Dock plugin or one `asus-aura` run holds it, the other is refused with
  `ControlBusy` (the command line exits 4, the plugin shows `BUSY`) and creates nothing.
- No credentials. The availability is read without COM: the registry (`HKCR\aura.sdk.1\CLSID`,
  `HKCR\CLSID\{...}\InprocServer32`), the DLL's file version, and LightingService's state (service control manager,
  query rights only).

## Interfaces declared (static comtypes definitions)

All are dual interfaces deriving from IDispatch (slots 0-6). Slots as read from the installed type library; the
read-only check `aura_api.layout_mismatches` compares the declarations with it (`asus-aura doctor`,
`tests/adapters/aura/test_windows_live.py`; it matched on 2026-12-22).

| Interface | IID | Slots used |
|---|---|---|
| IAuraSdk | {3CED2297-27BD-492C-9934-D1D153B0FAC1} | 7 `Enumerate(devType) -> IAuraSyncDeviceCollection`, 8 `SwitchMode()` |
| IAuraSdk2 (from IAuraSdk) | {EE69DBAE-33FF-4E45-B378-01797A59852D} | 9 `ReleaseControl(reserve)` |
| IAuraSyncDeviceCollection | {87FC56AB-99CA-4FD3-B561-2EEDD719DA57} | 7 `_NewEnum` (declared, unused), 8 `Count`, 9 `Item(i)` |
| IAuraSyncDevice | {6A30D789-F5DA-4F26-BF09-6DFB9DEDF91E} | 7 `Lights`, 8 `Type`, 9 `Name`, 10 `Width`, 11 `Height`, 12 `Apply()` |
| IAuraRgbLightCollection | {003065BC-B562-454E-ADCB-A9B70042D486} | 7 `_NewEnum` (unused), 8 `Count`, 9 `Item(i)` |
| IAuraRgbLight | {9AF6260E-4311-417D-B3EF-B85A34CF3244} | 7-12 `Red` / `Green` / `Blue` get and put (declared for the layout; never called), 13 `Name`, 14 `Color` get, 15 `Color` put |

## Calls used

| Name (gate) | Direction | Call | Encoding | Used by | Verified |
|---|---|---|---|---|---|
| `create aura.sdk.1` | - | `CoCreateInstance` as IAuraSdk2 | - | the first gesture; `list`, `set`, `off`, `effect`, `release` | class registered and layout matched on this PC (read only); not yet created |
| `IAuraSdk2.SwitchMode` | write (takes control) | `SwitchMode()` | - | right after creating | simulator only |
| `IAuraSdk2.Enumerate` | read | `Enumerate(0)` (every device; the types are filtered after) | UI4 | after `SwitchMode` | simulator only |
| collection and device reads | read | `Count`, `Item(i)`, `Name`, `Type`, `Width`, `Height`, `Lights`, `Lights.Count`, `Lights.Item(i)` | I4 / UI4 / BSTR | listing; the first write of a device | simulator only |
| `IAuraRgbLight.Color.put` | write | `Color = value` per LED | UI4 0x00BBGGRR (red in bits 0-7) | every frame | simulator only |
| `IAuraSyncDevice.Apply` | write | `Apply()` per device | - | every frame | simulator only |
| `IAuraSdk2.ReleaseControl` | write (hands back) | `ReleaseControl(0)` | UI4, must be 0 | Back to Armoury Crate, plugin exit, failures, the end of a command | simulator only |

Per gesture: the first press or turn creates the class, calls `SwitchMode` and `Enumerate(0)`, then writes every
device; later changes write only the devices whose look changed (all of them for an "all devices" action); a running
effect writes its devices every frame. An identical frame is never written twice.

### Device types (the allow-list)

From the IAuraSdk reference: 0x00010000 motherboard, 0x00011000 LED strip on the motherboard, 0x00012000 all-in-one
PC, 0x00020000 graphics card, 0x00030000 display, 0x00040000 headset, 0x00050000 microphone, 0x00060000 external HDD,
0x00061000 external BD drive, 0x00070000 DRAM, 0x00080000 / 0x00080001 keyboards, 0x00081000 / 0x00081001 notebook
keyboards, 0x00090000 mouse, 0x00091000 mousepad, 0x000B0000 chassis, 0x000C0000 projector, 0x000D1000 water cooler.
A listed device of any other type is never written. Device ids are `<type>-<name>-<n>` (for example
`00010000-aura-mainboard-1`), stable while the hardware is.

## Effects and pacing

| Effect | Drawn as | Periods (slow / normal / fast) |
|---|---|---|
| static | one colour at the brightness | - |
| breathing | the colour from 10 % to 100 % of the brightness and back (raised cosine) | 6 / 4 / 2 s |
| colour cycle | the hue round the wheel (white becomes a full colour) | 30 / 12 / 5 s |
| rainbow | the hues spread over the LEDs, moving | 10 / 5 / 2.5 s |

Writes are paced at 60 ms per device (`gate.FRAME_INTERVAL`, ASUS's suggestion); every adapter refuses a second
`Apply()` on one device within 30 ms (`gate.MIN_APPLY_INTERVAL`). Fast knob turns are coalesced: only the latest
look is written. Brightness scales the colour (the SDK has no brightness).

## Errors

| Condition | Meaning | What the plugin does |
|---|---|---|
| class not registered, DLL missing | no Aura SDK | `NO AURA SDK`, presses refused; `doctor` exit 3 |
| LightingService stopped or not installed | the SDK has no service behind it | `SERVICE OFF`, presses refused |
| `CoCreateInstance` fails | the SDK cannot be created | `ERROR`, control released; the next press tries again |
| `SwitchMode`, `Enumerate`, a write or `Apply` fails or times out | the SDK refused | `ERROR`, `ReleaseControl(0)` sent, the change dropped |
| a target id not listed | the device is gone | `SET UP` on that action |

## Considered and not used

The Aura Game SDK REST server (`127.0.0.1:27339`, installed here), the internal class `asus.aura`, Windows Dynamic
Lighting (no LampArray device on this PC), direct USB HID to the AURA LED Controller (0B05:19AF), the OpenRGB SDK
server, and SMBus / DRAM access. Why: [feasibility.md](feasibility.md).

## Safety rules

- Only the calls in the table above are made, enforced by `domain/gate.py` in every adapter (the COM binding, the
  simulator, the dry run); the COM adapter's tests record every member it touches.
- Never: `asus.aura` and its members (hardware modes, `SetEnabled`, `Reset`, standby effects, `LightCount` put,
  `AURASetPriorityList`, `SetBiosOnOff` / `SetBiosStandbyOnOff`), the IAuraSdk3 members, the `Red` / `Green` /
  `Blue` puts, USB / HID / WinUSB / SMBus, service control of Armoury Crate.
- Control only on a user gesture; handed back on the Release key, at exit and after a failure; nothing saved to
  the hardware.

## Untested

- Every call against the real SDK (procedure: [hardware-test.md](hardware-test.md)): the device names, types and LED
  counts on the PRIME Z790-P, write latency, what `ReleaseControl` restores, what happens after a crash, Armoury
  Crate's behaviour while the plugin holds control, whether the SDK needs a message loop in the worker thread (the
  worker uses the multithreaded apartment).
