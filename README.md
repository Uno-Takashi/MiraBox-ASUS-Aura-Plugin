# ASUS Aura Plugin for MiraBox Stream Dock (Unofficial)

[![CI](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/actions/workflows/ci.yml/badge.svg)](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/actions/workflows/ci.yml)
[![Coverage](https://raw.githubusercontent.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/python-coverage-comment-action-data/badge.svg)](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/tree/python-coverage-comment-action-data)
[![Release](https://img.shields.io/github/v/release/Uno-Takashi/MiraBox-ASUS-Aura-Plugin)](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/total)](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/releases)
![Platform](https://img.shields.io/badge/platform-Windows-informational)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A [MiraBox Stream Dock](https://www.mirabox.com/) plugin that controls the **lighting of ASUS Aura devices** (the
motherboard, its LED strips, DRAM and the other devices Aura lists) from keys and knobs: **on / off, colour,
brightness and effects**. It goes through ASUS's own **Aura SDK**, which Armoury Crate installs on Windows, so
Armoury Crate keeps running and gets the lighting back whenever you want.

**Unofficial**: this project is not affiliated with, endorsed by or supported by ASUS or MiraBox. ASUS and Aura are
named only to say what it works with; no ASUS logo is used.

> **Status: on hold.** On the development PC (ASUS PRIME Z790-P, Armoury Crate 6.7.6.0, Aura SDK 3.08.01, AURA
> Service 3.11.08) the Aura SDK takes control but lists **no devices** (`Enumerate(0)` returns an empty collection),
> so nothing can be lit through it; the lights never changed. ASUS's forum reports the same with recent Armoury
> Crate versions. Everything else is built and tested against a simulator and the binaries are smoke-tested; see
> the first hardware session in [docs/hardware-test.md](docs/hardware-test.md#results) and the open options in
> [docs/feasibility.md](docs/feasibility.md#first-hardware-session-2026-12-22).

## Actions

| Action | Where | Shows | Press | Turn |
|---|---|---|---|---|
| Lighting On / Off | key | a lit or dark bulb, `ON` / `OFF` | on / off (off makes every LED black) | - |
| Lighting Preset | key | a drop and its caption | show the preset's colour, effect and brightness | - |
| Lighting Effect | key | the effect's icon and name | the next effect: static, breathing, colour cycle, rainbow | - |
| Back to Armoury Crate | key | an arrow back, dim when Armoury Crate already has the lights | hand the lights back to Armoury Crate | - |
| Lighting Brightness (knob) | knob, N4 Pro control bar | brightness %, the colour, the effect | on / off | brightness +- step, stops at 0 and 100 % |
| Lighting Colour (knob) | knob | the hue on a colour bar | white and back | hue +- step, round the colour wheel |
| Lighting Effect (knob) | knob | the effect, one dot per effect | show the effect shown | choose an effect (nothing changes until the press) |

The **first press or turn takes control of the lighting from Armoury Crate** (the SDK lets one program at a time set
the colours); Armoury Crate's own effect pauses until you press **Back to Armoury Crate**, quit Stream Dock, or
restart the PC. Nothing is saved to the hardware: after a restart Armoury Crate's profile is back. A change writes
only the devices its action names: a key set to one device never touches the others.

### Settings

| Setting | Values | Default | Applies to |
|---|---|---|---|
| Devices | all Aura devices, or one of the devices found (press &#x21bb; to find them: this takes control from Armoury Crate without changing the lights, and lists them again later so new devices appear; Back to Armoury Crate gives control back) | all | every action but Back to Armoury Crate |
| Colour, Effect, Brightness, Speed, Caption | a colour; static / breathing / colour cycle / rainbow; 10-100 %; slow / normal / fast; up to 12 characters | white, static, 100 %, normal, the colour code | Lighting Preset |
| Speed | slow, normal, fast | normal | Lighting Effect key and knob |
| Step | 1, 5, 10 % (brightness); 5, 10, 15, 30 degrees (colour) | 5 %, 10 degrees | the brightness and colour knobs |
| Theme | white (like the built-in knobs), the lighting colour, white with coloured states | white | the three knobs |

### Knobs

Layout A in the three themes, every state (rendered by the plugin's own code with `scripts/screenshots.py`):

![Knob states: on, off, rainbow, pending, released, service off, error; the colour knob; the effect knob](docs/images/knob-states.png)

### Keys

Keys stay white and never show the lighting colour:

![Key states: on, off, released, service off, error, preset, the four effects, release](docs/images/key-states.png)

| On screen | Meaning |
|---|---|
| `RELEASED`, `--` | Armoury Crate has the lights (also before the first press). The plugin cannot read Armoury Crate's colours. |
| A dot right of the value | A change shown at once, not yet written. |
| `SERVICE OFF`, `NO AURA SDK`, `WINDOWS ONLY` (dim) | The Aura SDK cannot be used: Armoury Crate's LightingService is not running, the SDK is not installed, or this is not Windows. Presses are refused with a warning. |
| `ERROR` | Taking control or writing failed; the plugin handed control back. The next press tries again. |
| `BUSY` | The command line (`asus-aura`) holds the lighting right now. Wait until it ends, then press again. |
| `SET UP` | The action names a device that was not found. Pick it again in its settings. |

## Requirements

| | |
|---|---|
| System | Windows 10 / 11, 64-bit. **macOS and Linux are not supported**: ASUS's Aura SDK exists only on Windows (ASUS offers no Aura control on macOS), and MiraBox Stream Dock has no Linux version. |
| ASUS software | Armoury Crate with its **LightingService** running, which installs the Aura SDK (COM class `aura.sdk.1`; seen here: "ASUS Aura SDK 3.08.01", "AURA Service 3.11.08", Armoury Crate 6.7.6.0). |
| Devices | What the Aura SDK lists: motherboards and their LED headers, DRAM, graphics cards, and the other Aura device types ASUS documents. Developed for an ASUSTeK PRIME Z790-P. |
| MiraBox Stream Dock | The MiraBox Stream Dock software on Windows (the sibling plugins run on 3.10.206). The knobs need a device with knobs and a control bar (N4 Pro); the keys work on any device. |

## Install

Every [release](https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin/releases/latest) has:

| File | For |
|---|---|
| `com.unotakashi.asusaura.sdPlugin.zip` | the MiraBox Stream Dock plugin (Windows) |
| `asus-aura-<version>-windows-x86_64.zip` | the [command line](#command-line) |
| `SHA256SUMS.txt` | checksums of the files above |

Both zips carry `LICENSE`, `THIRD_PARTY_NOTICES.md` and `THIRD_PARTY_LICENSES.txt`, the full licence texts of
everything the binaries bundle.

The builds are made by [GitHub Actions](.github/workflows/build.yml) from the tagged commit, with build provenance
attestations (`gh attestation verify <file> --repo Uno-Takashi/MiraBox-ASUS-Aura-Plugin`).

### The plugin

1. Download `com.unotakashi.asusaura.sdPlugin.zip`.
2. Quit MiraBox Stream Dock completely (right-click the tray icon, then Exit).
3. Unzip it into `%APPDATA%\HotSpot\StreamDock\plugins\`, so that you get a `com.unotakashi.asusaura.sdPlugin`
   folder there.
4. Start Stream Dock. The actions are in the **ASUS Aura (Unofficial)** category.

To update, quit Stream Dock and replace the folder (the running plugin cannot be overwritten). To uninstall, quit
Stream Dock and delete the folder. The binaries are not code-signed: Windows SmartScreen or an antivirus may warn
about `AsusAura.exe`.

### The command line

Unpack the zip and put `asus-aura.exe` on your `PATH`.

## Command line

`asus-aura` uses the same code as the plugin. `doctor` only reads; every other command takes control from Armoury
Crate and hands it back when it ends.

```text
asus-aura doctor [--json]                  is the Aura SDK there, is LightingService running, does the binding match
asus-aura list [--hold S] [--json]         take control, list the devices, hand control back
asus-aura set COLOR [--brightness N] [--target ID] [--hold S] [--no-release] [--json]
asus-aura off [--target ID] [--hold S]     every LED black while control is held
asus-aura effect NAME [--color C] [--speed slow|normal|fast] [--seconds S] [--json]
asus-aura release                          take control and hand it straight back (Armoury Crate's lighting)
asus-aura --dry-run ...                    print the SDK calls a command would make, make none
asus-aura --simulator ...                  simulated devices instead of the real SDK
```

`--hold S` keeps control for S seconds before handing it back (Ctrl+C ends the wait); `effect` reports the frames
per second, the time the writes took and the CPU use. Exit codes: 0 done, 2 usage, 3 the SDK is not available,
4 control or a write failed, 5 not supported here, 6 invalid value, 7 no such device, 130 interrupted (Ctrl+C;
whatever was taken is handed back first).

### As a Python library

```python
from asus_aura import availability, open_session, parse_hex, preset

print(availability().reason or "ready")  # reads only
with open_session() as aura:  # takes control on the first call that needs it
    for device in aura.devices():
        print(device.id, device.name, device.lights)
    aura.show(preset(parse_hex("#b44dff"), brightness=60))
# leaving the block hands the lights back to Armoury Crate
```

## How it works

ASUS's Aura SDK is a COM server that Armoury Crate's LightingService provides. The plugin creates it in process
(`aura.sdk.1`, as IAuraSdk2), takes control with `SwitchMode()`, lists the devices with `Enumerate(0)`, sets every
LED's colour and calls `Apply()`, and hands control back with `ReleaseControl(0)`. The documented SDK sets colours
only, so the plugin draws breathing, colour cycle and rainbow itself, one frame about every 60 ms, and brightness
scales the colour. Every SDK call goes through a write gate that names the allowed members and refuses the rest.
Details and sources: [docs/protocol.md](docs/protocol.md); why this way in: [docs/feasibility.md](docs/feasibility.md).

## Safety

- Only the documented Aura SDK members are used: create `aura.sdk.1`, `SwitchMode`, `Enumerate(0)`, the read-only
  properties of devices and lights, `IAuraRgbLight.Color` with a 24-bit colour, `Apply`, and `ReleaseControl(0)`,
  on device types ASUS documents, at most one `Apply()` per device every 30 ms.
- Never: the SDK's internal class `asus.aura` (it can change hardware modes and the BIOS's LED setting), USB, HID or
  SMBus access, stopping or reconfiguring Armoury Crate or its services, or saving anything to the hardware.
- Control is taken only when you press or turn something, and handed back on Back to Armoury Crate, when Stream
  Dock ends the plugin, and after any failure.
- One program at a time: the plugin and the command line never hold the lighting together (a named mutex in your
  Windows session). While one holds it, the other is refused: the command line exits 4 ("busy"), the plugin shows
  `BUSY`.

## Troubleshooting

| Problem | Fix |
|---|---|
| The actions do not appear | Restart Stream Dock; it reads new plugins only at start-up. |
| `SERVICE OFF` or `NO AURA SDK` | Start or repair Armoury Crate (its LightingService must run). `asus-aura doctor` says what is missing. |
| `ERROR` after a press | See `logs\plugin.log` in the plugin folder (`%APPDATA%\HotSpot\StreamDock\plugins\com.unotakashi.asusaura.sdPlugin\logs`). |
| Armoury Crate's lighting does not come back | Press Back to Armoury Crate, or run `asus-aura release`. |
| `asus-aura` says "busy" (exit 4) | The Stream Dock plugin holds the lighting: press Back to Armoury Crate there (or quit Stream Dock) first. If it adds "it runs as administrator", the other program was started elevated: end it there, or run this one as administrator too. |
| A device is missing | Press &#x21bb; in the settings; only device types ASUS documents are used. |

## Untested

- Real Aura hardware: not tried yet (see the status note above); [docs/hardware-test.md](docs/hardware-test.md) is
  the procedure, to be run with the owner present.
- The plugin on a real Stream Dock: not tried yet (same procedure, part B).

## Development

The code is organised in layers (Clean Architecture): a pure `domain` (colours, devices, looks, effects, the write
gate), an `application` layer (the lighting engine the actions share, a session for the command line), `adapters`
(the Aura SDK over COM, the simulator, pictures, Stream Dock, command line) and composition roots; a test enforces
the dependency rule. The tests run without hardware, with 100 % branch coverage.

See [docs/development.md](docs/development.md) for set-up with [uv](https://docs.astral.sh/uv/), the simulator
(`ASUS_AURA_SIMULATOR=1`, or `=multi`), building and releasing. Contributions are welcome:
[CONTRIBUTING.md](CONTRIBUTING.md). AI coding agents: read [AGENTS.md](AGENTS.md). Design choices:
[docs/design.md](docs/design.md).

## Credits

- The plugin runtime and the property inspector are derived from
  [MiraboxSpace/StreamDock-Plugin-SDK](https://github.com/MiraboxSpace/StreamDock-Plugin-SDK) (MIT).
- The SDK interfaces follow ASUS's
  [Aura SDK developer guide](https://www.asus.com/microsite/aurareadydevportal/index.html) and the type library of
  the installed SDK.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## License

[MIT](LICENSE). This project is unofficial and not affiliated with or endorsed by ASUS or MiraBox. ASUS, Aura,
Armoury Crate and Stream Dock are trademarks of their respective owners.
