# Feasibility

Checked on 2026-12-22 for the MiraBox ASUS Aura plugin (unofficial; not affiliated with ASUS or MiraBox).
Verdict: **Go with limits**, through ASUS's Aura SDK only (approved by the user on 2026-12-22; see "Decisions").

## Summary

- Interface: the **Aura SDK** COM class `aura.sdk.1` (`AuraServiceLib`, IAuraSdk2), installed on this PC as
  "ASUS Aura SDK 3.08.01" and served by Armoury Crate's LightingService 3.11.08.
  Docs: https://www.asus.com/microsite/aurareadydevportal/index.html
- Authentication: none. The class is a local in-process COM server (`AuraSdk_x64.dll`, signed by ASUSTeK).
- Limits: the documented API sets per-LED colours only. Effects must be animated by the plugin, and brightness
  is simulated by scaling RGB. While the plugin holds control, Armoury Crate's own effect is paused. It comes
  back when the plugin releases control or exits. The plugin cannot read the Armoury Crate profile.
- Operating systems: Windows 11 only. ASUS offers no Aura control on macOS, and the board is in this Windows PC.
- Stream Dock: N4 Pro (keys 144x144, knob segment 176x112), as used by the sibling plugins (MiraBox Stream Dock
  3.10.206). The user still has to confirm the device and version.
- Not possible / limits: Armoury Crate's hardware effects through the documented API, persistence across
  reboots (by design: the profile returns), and macOS. The alternatives are listed under "Options compared".

## Options compared

| # | Way in | Capabilities | Coexists with Armoury Crate | Licence / terms | Risk | Verdict |
|---|---|---|---|---|---|---|
| 1 | **Aura SDK (COM `aura.sdk.1`)** | Per-LED colour on each device (`Enumerate`, `Lights[i].Color`, `Apply`). No effect, brightness or mode members in IAuraSdk/2/3. | Yes, by design. `SwitchMode` takes control and `ReleaseControl(0)` gives it back ("set to default effect"). Since 1.02.01, control is also released when the app shuts down properly. | ASUS publishes no SDK licence or developer agreement (unknown). Nothing is redistributed: the plugin calls the COM server Armoury Crate installed. Name ASUS/Aura only descriptively; no logos. | Low. Writes are volatile and nothing is saved to the controller. Forum reports of LightingService breaking after Armoury Crate updates. | **Recommended** |
| 1b | Aura Game SDK REST (`http://127.0.0.1:27339/AuraSDK`) | Same idea over HTTP: acquire (POST), release (DELETE), device list, colours. No brightness. | Yes (made for games). | As 1 (no published terms). | Low. Made for games, and extra ASUS packages must stay installed. | Fallback if COM fails |
| 1c | Internal COM class `asus.aura` (AuraDevelopement, same DLL) | Hardware modes (`SetMode`, `Effects`), standby effects, `SetEnabled`, LED counts, **BIOS on/off** (`IAuraMbHal.SetBiosOnOff`). | Unknown | Undocumented, internal to Armoury Crate | High. It can change firmware/BIOS-level settings. | **Never** |
| 1d | Windows Dynamic Lighting (HID LampArray API) | Per-lamp colours, BrightnessLevel, effects namespace | Competes with Armoury Crate (ASUS: put Armoury Crate first or turn Dynamic Lighting off) | Microsoft API. Background control needs package identity (MSIX or a signed sparse package). | Medium | **Not available now**: no LampArray collection exists on this PC (probe below). Possibly later if the BIOS gets the option. |
| 2 | Direct USB HID to `0B05:19AF` MI_02 (usage page 0xFF72, usage 0x00A1), protocol as in OpenRGB's AsusAuraUSBController | 19 hardware modes, direct per-LED colour, commit to flash. No hardware brightness. | **No.** OpenRGB tells users to stop "LightingService for ASUS Aura". LightingService would overwrite or fight direct writes. | Protocol known only from GPL-2.0-or-later sources. Cite only; a clean reimplementation needs care. No ASUS documentation. | Medium-high. Flash wear from commits (0x3F 0x55), and an ARGB-mode switch (0x52 0x53) must never be sent. No bricking of this controller found, but OpenRGB's MSI USB code once bricked MSI controllers. | Not recommended |
| 3 | OpenRGB SDK server (TCP 6742, protocol v6 in OpenRGB 1.1, 2026-10-16) | Modes (UpdateMode, SaveMode), per-LED colour, profiles, other vendors' devices | **No** (same as 2: LightingService must be stopped) | OpenRGB is GPL-2.0-or-later. The plugin would only speak the documented TCP protocol (MIT client of our own; openrgb-python is GPL-3.0). | Medium. No authentication. Localhost only by default since 1.0rc3.1, and a Mac would need it opened to the LAN. The background service runs as admin, which turns SMBus/PawnIO access on. | Only if the user installs OpenRGB and gives up Armoury Crate lighting |
| 4 | SMBus / I2C RGB (motherboard SMBus Aura, DRAM) | -- | -- | -- | Hardware damage: OpenRGB documents bricked boards, corrupted DRAM SPD and the WinRing0 CVE-2020-14979 | **Never** |

## Findings

| Question | Answer | Source | Checked |
|---|---|---|---|
| Interface exists and is documented | Aura SDK v3.1 Developer's Guide (pages generated 2021-12-21). "Start from 3.02.04, Aura SDK v3.1 is released as part of Lighting Service library" (older builds obsolete). `SwitchMode`: "Aquire LED control. This method should be called once before all further AURA SDK operations"; "since version 1.02.01, the LED control will be released implicitly if the application is shut down properly". `ReleaseControl`: "The LED effects of all Aura devices will be set to default effect". ProgID `aura.sdk.1`, CLSID {05921124-5057-483E-A037-E9497B523590}. | https://www.asus.com/microsite/aurareadydevportal/index.html, https://www.asus.com/microsite/aurareadydevportal/installation.html, https://www.asus.com/microsite/aurareadydevportal/interface_aura_service_lib_1_1_i_aura_sdk.html, https://www.asus.com/microsite/aurareadydevportal/interface_aura_service_lib_1_1_i_aura_sdk2.html | 2026-12-22 |
| API surface | IAuraSdk: `Enumerate(devType)`, `SwitchMode()`. IAuraSdk2 adds `ReleaseControl(0)`. IAuraSyncDevice: `Lights`, `Apply()`, `Type`, `Name`, `Width`, `Height`. IAuraRgbLight: `Color` (0x00BBGGRR), `Red`/`Green`/`Blue`. Types: 0x00010000 motherboard, 0x00011000 motherboard LED strip, 0x00070000 DRAM. The DLL on this PC also has an undocumented IAuraSdk3 (`RequireTokenByType`, `RequireDeviceControlState`). | ASUS pages above; the type library read on this PC (probe 4) | 2026-12-22 |
| Effects and brightness | Not in the documented API. ASUS suggests updating about every 60 ms for animation and warns that `Apply()` is slow I/O. Brightness must be done by scaling RGB. | https://www.asus.com/microsite/aurareadydevportal/tips.html | 2026-12-22 |
| Authentication and credentials | None (local COM) | -- | 2026-12-22 |
| Rate limits, push or poll, latency | No quota. Write latency unknown; measure with the user. Nothing pushes state, and the Armoury Crate profile cannot be read. | -- | 2026-12-22 |
| Reach on Windows | Yes. 64-bit in-process DLL; Python can call it through comtypes (MIT) or pywin32. Runs as the signed-in user; no admin needed (to confirm in the hardware test). | registry (probe 3) | 2026-12-22 |
| Reach on macOS | No. ASUS's "Armoury Crate Gear for Mac" covers 4 peripherals and has no motherboard or Aura control. | https://www.asus.com/support/faq/1051900/ | 2026-12-22 |
| Stream Dock controls on the user's device | N4 Pro: keys 144x144, knob segment 176x112, as verified with the sibling plugins. Device and version still to confirm. | the skill's references/hardware-notes.md | 2026-12-22 |
| Exclusive access (vendor software, other processes) | LightingService owns the controller. The SDK is its client API, so they coexist. Direct HID and OpenRGB need LightingService stopped. Use one SDK client at a time (the plugin and a test CLI must not hold control together). | https://openrgb-wiki.readthedocs.io/en/latest/asus/ASUS-Aura-USB/ (OpenRGB wiki), https://gitlab.com/OpenRGBDevelopers/OpenRGB-Wiki | 2026-12-22 |
| Write risks | SDK colour writes are volatile and released on exit. The internal class `asus.aura` can set BIOS on/off, LED counts and hardware modes: never used. Direct HID commit writes flash: not used. | type library (probe 4); OpenRGB AsusAuraUSBController sources (GPL-2.0-or-later, cited only) https://gitlab.com/CalcProgrammer1/OpenRGB/-/tree/master/Controllers/AsusAuraUSBController | 2026-12-22 |
| Licence and trademarks | No SDK licence or developer agreement is published (unknown). The ASUS site terms grant no use of ASUS marks or logos without a written agreement. Name ASUS and Aura only to describe compatibility; no logos. | https://www.asus.com/campaign/aura/kr/download/ASUS_Aura_SDK_FAQ.pdf, https://rog.asus.com/ar/terms-of-notice/official-site/ | 2026-12-22 |
| Known breakage | Forum reports: LightingService crashing at boot after Armoury Crate 6.4.7 / Aura Service 3.10.04, and devices missing after 6.3.6. Artemis issue #709: the SDK stopped working after an update. | https://rog-forum.asus.com/t5/armoury-crate/aura-lighting-service-crashes-on-each-boot/td-p/1137322, https://github.com/Artemis-RGB/Artemis/issues/709 | 2026-12-22 |
| Precedent (citations only) | RGB.NET.Devices.Asus (LGPL-2.1) calls `SwitchMode`, then `Enumerate(0)`, then `ReleaseControl(0)` on dispose. Artemis and Aurora use it through RGB.NET. OpenRGB does not use the SDK. | https://github.com/DarthAffe/RGB.NET | 2026-12-22 |

## Probes on the real service or device

All read-only, run 2026-12-22 from WSL through Windows PowerShell (`powershell.exe`). No HID report was sent,
no COM object was created, and no service was touched. Identifiers (device instance ids) are redacted.

| Date | Command or request (read-only) | Device / account | Result |
|---|---|---|---|
| 2026-12-22 | 1. `Get-PnpDevice -PresentOnly` filtered on `VID_0B05`, with `Get-PnpDeviceProperty` for hardware and compatible ids | ASUSTeK PRIME Z790-P, BIOS 9063A (2024-10-23), Windows 11 build 26300.10253 | `USB\VID_0B05&PID_19AF` composite device. **MI_00**: "AURA LED Controller", vendor class 0xFF, **WinUSB** driver (not HID). **MI_02**: HID, one collection `HID_DEVICE_UP:FF72_U:00A1` (vendor-defined), the one OpenRGB uses. |
| 2026-12-22 | 2. HID collections of every vendor checked for usage page 0x59 (LampArray) | all HID devices | **None.** Windows Dynamic Lighting has nothing to drive here. `HKCU\Software\Microsoft\Lighting` has `AmbientLightingEnabled=1` (a user setting; no device uses it). |
| 2026-12-22 | 3. Registry: `HKCR\aura.sdk`, `aura.sdk.1`, `CLSID\{05921124-...}`, `TypeLib\{F1AA5209-...}` | -- | `aura.sdk` (CurVer `aura.sdk.1`) registered. InprocServer32 is `C:\Program Files\ASUS\AuraSDK\AuraSdk_x64.dll` (x86 twin under WOW6432Node), ThreadingModel Both. TypeLib `AuraServiceLib` 1.0. DLL file version 3.08.01.0, signed by ASUSTeK COMPUTER INC. The internal class `asus.aura` (AuraDevelopement, {34B707DC-...}) is registered to the same DLL. |
| 2026-12-22 | 4. Type library read from the DLL as a data file (`LoadLibraryEx` with `LOAD_LIBRARY_AS_DATAFILE`, then `LoadTypeLibEx` with `REGKIND_NONE`; no code from the DLL runs, no object is created) | AuraSdk_x64.dll 3.08.01 | Public coclass `AuraSdk` (default IAuraSdk; IAuraSdk2/IAuraSdk3 in the library). IAuraSyncDevice and IAuraRgbLight as documented. Internal IAuraDevice/IAuraMotherboard have `SetMode`, `Effects`, `StandbyEffects`, `SetEnabled`, `Reset`, `LightCount` (settable), `WDLDeviceStatus`. IAuraMbHal has `SetBiosOnOff` / `SetBiosStandbyOnOff`. |
| 2026-12-22 | 5. Services (`Get-CimInstance Win32_Service`), processes (`Get-Process`), installed programs (Uninstall keys, `Get-AppxPackage`) | -- | Running services: LightingService 3.11.08.0 ("ASUS AURA SYNC lighting service", Auto), ArmouryCrateService 6.7.4.0, asComSvc, AsusCertService, AsusFanControlService, ROG Live Service. Processes: ArmouryCrate 6.7.6.0, ArmourySocketServer, ArmourySwAgent, ArmouryHtmlDebugServer. Installed: Armoury Crate (Appx) 6.7.6.0, AURA Creator 4.7.4.0, ASUS Aura SDK 3.08.01, AURA Service 3.11.08, AURA Motherboard HAL 1.6.1.9, AURA Extension Card HAL 1.1.0.20, ASUS Ambient HAL 7.24.0.0, AURA DRAM Component 1.1.31, Kingston AURA DRAM Component 1.1.44, AURA lighting effect add-on 0.0.61, GameSDK Service 1.0.6.0. |
| 2026-12-22 | 6. OpenRGB: install folders, Uninstall keys, `Get-Command`, processes; listeners on TCP 6742 and 27339 (`Get-NetTCPConnection -State Listen`) | -- | **OpenRGB not installed**, nothing on 6742. `127.0.0.1:27339` is listening, owned by PID 4 (http.sys): most likely the Aura Game SDK REST server of GameSDK Service. No request was sent to it. |

## Verified and unverified

- Verified on this PC (read-only): the controller's USB interfaces and HID usage page, the absence of a LampArray
  collection, the Aura SDK registration and its type library, the ASUS components and versions, LightingService
  running, OpenRGB absent.
- Verified only from documentation: the SDK behaviour (`SwitchMode`, `ReleaseControl`, release on shutdown,
  colour format, device types), the Game SDK REST API, the OpenRGB protocol and warnings.
- Not verified (needs the user present, because the first real call takes control from Armoury Crate; ASUS
  says `SwitchMode` "should be called once before all further AURA SDK operations", so even listing devices
  takes control):
  - which devices and LED counts the SDK lists on this board (onboard LEDs, ARGB and RGB headers, DRAM);
  - write latency, and the CPU cost of software effects;
  - what `ReleaseControl` restores (the user's Armoury Crate profile or a default effect);
  - what happens after a crash without release;
  - what happens when the user changes lighting in Armoury Crate while the plugin holds control;
  - whether the plugin needs administrator rights (expected: no).
- Also not verified: the SDK's licence terms, the BIOS "Windows Dynamic Lighting" item on BIOS 9063A, what uses
  the MI_00 WinUSB interface, and the owner of port 27339.

## Risks and safety rules

- Use only the documented `aura.sdk.1` members listed in [plan.md](plan.md#safety) and [protocol.md](protocol.md). Never create `asus.aura`
  (AuraDevelopement), never send HID or WinUSB traffic to 0B05:19AF, never touch SMBus or DRAM directly.
- Never stop, restart or reconfigure Armoury Crate or its services, and never change Windows Dynamic Lighting
  settings.
- Take control only on a user gesture, and hand it back (`ReleaseControl(0)`) on the Release key, on exit and on
  fatal errors. Restoring the previous lighting means handing control back to Armoury Crate.
- One SDK client at a time: whoever takes control first (the plugin, or one `asus-aura` run) holds a named mutex in
  the logon session (`Local\com.unotakashi.asusaura.control`) until it hands control back; the other is refused
  (the command line exits 4 with "busy", the plugin shows `BUSY`).
- Fail soft: if LightingService is not running, the class is missing or a call fails, show "unavailable" and keep
  retrying slowly. Never fall back to another interface on its own.

## Decisions

The user decided on 2026-12-22 (asked with these options; the recommendation is what the report proposed):

| # | Question | Options shown | Decision |
|---|---|---|---|
| 1 | Interface | Aura SDK COM (recommended); Game SDK REST; OpenRGB; direct HID | **Aura SDK COM, `aura.sdk.1` only.** The Game SDK REST server, OpenRGB, direct HID, SMBus and the internal class `asus.aura` are considered and rejected (table above) and are not used. |
| 2 | Armoury Crate's effect paused while the plugin holds control | acceptable / not | **Acceptable.** Control is taken only on a user gesture and handed back with `ReleaseControl` on the Release key, on exit and on fatal errors. |
| 3 | Stopping or disabling LightingService | yes / no (recommended: no) | **No.** Armoury Crate and its services are never stopped or reconfigured. |
| 4 | Installing OpenRGB | yes / no (recommended: no) | **No.** |
| 5 | Software effects | breathing, colour cycle, rainbow (static always) | **Static, breathing, colour cycle and rainbow.** |
| 6 | Scope | the motherboard only; every device the SDK lists | **Every Aura device the SDK enumerates**, with an allow-list by device type and a target per action (all devices, or one). |
| 7 | Go / go with limits / stop | | **Go with limits.** |

The limits accepted with it: Windows only; colours set by the plugin, effects drawn by the plugin; brightness by
scaling; the Armoury Crate profile cannot be read; nothing persists across a reboot (the profile returns).

## Verified since (2026-12-22, reads only)

- The static comtypes declarations of the six interfaces used match the type library of the installed
  AuraSdk_x64.dll 3.08.01 (`asus-aura doctor`, `tests/adapters/aura/test_windows_live.py`; the type library is read
  as a data file, no SDK object is created).
- The read-only probes report the class registered, the DLL version 3.8.1.0 and LightingService running.
- The Windows binaries (`AsusAura.exe`, `asus-aura.exe`) were built with PyInstaller and pass their smoke tests on
  this PC (simulated SDK, dry run, doctor). No SDK object was created; the first real session follows
  [hardware-test.md](hardware-test.md).

## First hardware session (2026-12-22)

Run with the owner present, following [hardware-test.md](hardware-test.md). Result: **the Aura SDK lists no
devices on this PC, so the plugin is on hold** (the owner's decision on 2026-12-22).

- `asus-aura doctor` and the dry runs: as expected (SDK 3.8.1.0 registered, LightingService running, binding and
  layout match; nothing created).
- Step A1 (`asus-aura list --hold 10`): `SwitchMode` returned at once, then `Enumerate(0)` did not answer within the
  command's 20 s limit (exit 4 after about 74 s). The lights did not change at any point.
- A diagnostic script making only the gate's calls (create, `SwitchMode`, `Enumerate(0)`, `Count`,
  `ReleaseControl(0)`; no colour written) timed each call in both COM apartments:

  | Apartment | create | `SwitchMode` | `Enumerate(0)` | devices | `ReleaseControl(0)` |
  |---|---|---|---|---|---|
  | multithreaded (as the plugin) | 0.09 s | 0.02 s | 53 s | **0** | 28 s |
  | single-threaded (as ASUS's sample) | 0.09 s | 0.03 s | 0.01 s | **0** | 33 s |

- The lights followed Armoury Crate throughout. Windows Settings has no Dynamic Lighting page (no LampArray device).
- Armoury Crate itself lists and drives the devices ("Lighting & Aura Sync", with the Rainbow effect running), so
  only the legacy COM SDK's view is empty. Its "Lighting effects during gameplay" switch is ON with a game list:
  that is ASUS's game integration, which matches the Aura Game SDK REST server found listening on 127.0.0.1:27339
  in phase 1, and is the most likely working official interface on current Armoury Crate builds.
- ASUS's forum reports the same symptom (the SDK initialises but `Enumerate(0)` returns no devices with recent
  Armoury Crate builds); one workaround swaps the AuraSDK files for older ones, which this project will not do
  (it changes ASUS's installation): https://rog-forum.asus.com/t5/asus-software/aurasdk-does-no-longer-detect-all-devices/td-p/1037905
- Also learned: `ReleaseControl(0)` takes about 30 s on this PC, and `Enumerate(0)` can take close to a minute in
  the multithreaded apartment, so the 20 s limits in `ComAuraSdk` are too short for this service.

Options if the work resumes (each needs the owner's decision): a fixed Aura SDK from an ASUS update; ASUS's Aura
Game SDK REST server (installed and listening on 127.0.0.1:27339; not yet researched beyond that); Windows Dynamic
Lighting if ASUS ships it for this board (BIOS / Armoury Crate); or direct USB HID with Armoury Crate's
LightingService stopped (as OpenRGB does), which the owner has not approved.

## Open questions

- Answers to the "not verified" list, settled in the first hardware session with the user (procedure in
  [hardware-test.md](hardware-test.md)).
- Does the LightingService EULA (inside the Armoury Crate installer) say anything about third-party use of the
  SDK?
