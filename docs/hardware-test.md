# The first session with real Aura hardware

Nothing in this repository has touched real lights yet. This procedure is run **with the owner present**, on the
Windows PC with the ASUS board (developed for an ASUSTeK PRIME Z790-P, Armoury Crate 6.7.6.0, Aura SDK 3.08.01,
AURA Service 3.11.08). Every step that takes control says so; each one ends by handing the lights back to Armoury
Crate. Write the results into the table at the end and into [feasibility.md](feasibility.md) ("Verified").

Use the command line from a release zip, or a build from this repository (`dist\asus-aura.exe`, see
[development.md](development.md#building)). Open PowerShell in that folder.

## Before: reads only

1. `.\asus-aura.exe doctor` - must say `ready (nothing was created or changed)`, the SDK path and version,
   `LightingService running`, `binding loads` and `layout matches the installed SDK`. Exit code 0.
2. `.\asus-aura.exe --dry-run list` and `.\asus-aura.exe --dry-run set '#ff0000' --hold 10` - read the calls they
   would make (create, `SwitchMode`, `Enumerate(0)`, the colour writes, `ReleaseControl(0)`). Nothing is created.
3. Note what Armoury Crate shows now (effect and colours), so you can tell when it comes back.
4. Make sure the Stream Dock plugin does not hold the lighting (press Back to Armoury Crate, or quit Stream Dock):
   only one program of this plugin holds it at a time, so otherwise every command exits 4 with "busy".

## Part A: the command line (takes control)

| # | Command | Watch for | Record |
|---|---|---|---|
| 1 | `.\asus-aura.exe list --hold 10` | What the lights do at `SwitchMode` (they may go dark or freeze) and when the command ends (`ReleaseControl`): Armoury Crate's lighting should come back. | the device ids, names, types and LED counts printed; what the lights did; how long `list` took |
| 2 | `.\asus-aura.exe set '#ff0000' --target <the motherboard's id> --hold 10` | The motherboard turns red, the other devices keep... whatever `SwitchMode` left; after 10 s Armoury Crate's profile returns. | did only the motherboard change? did the profile return? |
| 2b | `.\asus-aura.exe set '#00ff00' --hold 10` | Every listed device turns green. | which LEDs changed (onboard, headers, DRAM) |
| 3 | `.\asus-aura.exe set '#0000ff' --hold 60`, then end it from Task Manager (End task on `asus-aura.exe`) during the hold | What LightingService does when a program holding control dies without releasing. | did Armoury Crate get the lights back by itself, and after how long? If not, run `.\asus-aura.exe release` and record whether that brought it back. |
| 3b | `.\asus-aura.exe set '#0000ff' --no-release` | The program drops the SDK object and ends COM without `ReleaseControl`, then ends properly (ASUS says control is then released implicitly). | did the profile return, and when? |
| 4 | `.\asus-aura.exe set '#ffffff' --hold 60`, and during the hold change the lighting in Armoury Crate | Who wins: Armoury Crate's change, or the plugin's colour? Does Armoury Crate say something? | the behaviour |
| 5 | `.\asus-aura.exe effect rainbow --seconds 60`, then `effect breathing --seconds 30` | Smoothness; the printed frames per second, write times and CPU use. | the numbers; any flicker |

If anything misbehaves: press Ctrl+C (the command hands control back), then `.\asus-aura.exe release`. A restart
always brings back Armoury Crate's profile (the plugin saves nothing to the hardware).

## Part B: the plugin on the Stream Dock (with the owner's consent to install it)

1. Quit MiraBox Stream Dock completely (tray icon, Exit). Unzip `com.unotakashi.asusaura.sdPlugin.zip` into
   `%APPDATA%\HotSpot\StreamDock\plugins\`. Start Stream Dock.
2. Place Lighting On / Off, Lighting Preset (`#b44dff`), Lighting Effect, Back to Armoury Crate on keys, and the three
   knobs on an N4 Pro. Expected before any press: Lighting On / Off, Lighting Effect and Back to Armoury Crate show
   `RELEASED` (the last one dimmed), Lighting Preset shows its caption (`#B44DFF`), knobs show `--` / `RELEASED`.
3. Turn the brightness knob: the plugin takes control (as in part A step 1), the knob shows the value at once with a
   dot, then without it.
4. Press the preset, step through the effects with the effect key, browse and press the effect knob, turn the
   colour knob (every theme in its settings), switch off and on.
5. In a knob's settings press &#x21bb;: the devices appear; pick one, check that only it changes.
6. Press Back to Armoury Crate: Armoury Crate's lighting returns, keys show `RELEASED`.
7. Quit Stream Dock while the plugin holds control: Armoury Crate's lighting should return (the plugin hands it back
   when the connection ends).
8. Send `logs\plugin.log` from the plugin folder.

## Results

| Step | Date | Result |
|---|---|---|
| doctor | 2026-12-22 | ready: SDK 3.8.1.0 registered, LightingService running, binding loads, layout matches; dry runs as expected |
| A1 list | 2026-12-22 | `SwitchMode` returned at once; `Enumerate(0)` exceeded the 20 s limit (exit 4 after about 74 s); the lights did not change. A diagnostic script (gate calls only, no colour) found `Enumerate(0)` returns **0 devices** in both COM apartments (53 s multithreaded, 0.01 s single-threaded) and `ReleaseControl(0)` takes about 30 s. See [feasibility.md](feasibility.md#first-hardware-session-2026-12-22). |
| A2 one device | 2026-12-22 | not run: no device listed |
| A3 crash without release | 2026-12-22 | not run |
| A3b proper exit without release | 2026-12-22 | not run |
| A4 Armoury Crate while held | 2026-12-22 | not run |
| A5 effects (fps, write ms, CPU) | 2026-12-22 | not run |
| B plugin | 2026-12-22 | not run; the plugin is on hold until the SDK lists devices (or another interface is chosen) |
