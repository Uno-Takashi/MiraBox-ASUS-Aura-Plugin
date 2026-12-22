# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, Copilot and others) working on this repository.
Humans: see [README.md](README.md) and [docs/development.md](docs/development.md).

## What this is

A MiraBox Stream Dock plugin written in Python and packaged with PyInstaller as `AsusAura.exe` (Windows only), plus a
command line (`asus-aura.exe`) and a Python library (`asus_aura`) that control ASUS Aura lighting through ASUS's Aura
SDK: the COM class `aura.sdk.1` that Armoury Crate's LightingService installs. Four keys (on / off, preset, next
effect, back to Armoury Crate) and three knobs (brightness, colour, effect) on every device the SDK lists or on one.
The SDK sets colours only; the plugin draws the effects frame by frame. Unofficial; not affiliated with ASUS or
MiraBox. macOS and Linux are not supported (no Aura SDK there).

## Commands

```bash
uv sync                          # set up
uv run pytest -q                 # tests with branch coverage (fails under 95 %); no hardware, no SDK needed
uv run ruff check . && uv run ruff format --check .
uv run python cli.py --simulator list       # the command line on the simulated SDK
uv run python cli.py --dry-run set '#ff0000'   # the SDK calls a command would make (makes none)
uv run python scripts/make_images.py        # after changing adapters/render or the icon grids
uv run python scripts/screenshots.py        # regenerate docs/images
```

Building (on Windows): `uv run pyinstaller --noconfirm main.spec` (then `scripts/exe_smoke.py` and
`scripts/package.py plugin`) and `uv run pyinstaller --noconfirm cli.spec` (then `scripts/cli_smoke.py` and
`scripts/package.py cli`); before packaging, `scripts/licenses.py` writes the full licence texts of what the binaries
bundle. CI (`ci.yml`, on pushes to `main`, pull requests and manual runs) runs the checks (`test.yml`) and builds on
`windows-latest` (`build.yml`); a `v*` tag runs both again and then publishes a release (`release.yml`). Environment: `.devcontainer/` (simulator only).
Maintenance: `.claude/skills/maintenance/SKILL.md`; releases: `.claude/skills/release/SKILL.md`.

## Layers (Clean Architecture)

`src/asus_aura/`, with the dependency rule enforced by `tests/test_architecture.py`:

```
domain  <-  application  <-  adapters  <-  composition roots
```

- `domain/` - pure Python, no I/O, no threads, no clock, no comtypes / ctypes / PIL / websocket. `gate` (the write
  gate: every allowed SDK call, its arguments, pacing), `devices` (the device-type allow-list, `AuraDevice`, stable
  ids, targets), `look` (`Look`, its changes, the settings parsers), `effects` (frames of the software effects),
  `colors`, `availability`, `errors`.
- `application/` - ports and use cases; imports only the domain (and `threading`, `time`). `ports` (`AuraSdk`,
  `Scheduler`, `TaskRunner`, `Clock`, `Log`), `engine` (`LightingEngine`: the one writer the plugin's actions share,
  control on a gesture, coalesced and paced writes, effects, hand-back; `EngineView`), `session` (`AuraSession` for
  the library and the command line), `use_cases` (summaries).
- `adapters/`:
  - `aura/` - `com` (`ComAuraSdk`: COM on a worker thread, every call through the gate) over `aura_api` (comtypes,
    static definitions of the six interfaces used, plus the read-only layout check against the installed type
    library; Windows only), `windows_probe` (registry, service control manager, file version; Windows only),
    `dry_run`, `unsupported`.
  - `simulator/` - simulated devices behind the same port, with the gate and the documented call order; scenarios
    for ASUS_AURA_SIMULATOR (`1`, `multi`, `stopped`, `missing`, `refuse`, `real-status`).
  - `render/` - the "led" icon grids and the white key faces and themed control-bar segments, from plain view
    models (imports no domain or application).
  - `streamdock/` - `runtime/` (WebSocket, dispatch, `Action`, `Timer`, `Logger`; derived from the MiraboxSpace SDK),
    `actions/` (the seven controllers; `action_factory(engine)`), `presenter` (EngineView -> pictures).
  - `cli/` - `asus-aura`, a second composition root.
- Composition roots: `asus_aura/__init__.py` + `library.py` (`open_session`, `availability`, the SDK choice incl.
  ASUS_AURA_SIMULATOR), `main.py` (the plugin; hands the lights back when the connection ends), `adapters/cli/app.py`.
  The root `main.py` and `cli.py` only put `src` on the path (PyInstaller entry points).
- `com.unotakashi.asusaura.sdPlugin/`: manifest, property inspectors (`pi.js` binds `data-setting` fields and fills
  the device list from `listDevices` / `findDevices`), images. `design/final/`: the chosen icons as SVG sources.

## Rules

- **Dependency rule.** Inner layers never import outer ones. New domain code is pure; new I/O goes into an adapter
  behind a port. `tests/test_architecture.py` must pass.
- **Lighting safety (the Aura SDK).** Only the calls in `domain/gate.py` are ever made, and every adapter asks the
  gate first: create `aura.sdk.1` (CLSID {05921124-5057-483E-A037-E9497B523590}) as IAuraSdk2; `SwitchMode()`;
  `Enumerate(0)`; the reads `Count`, `Item`, `Name`, `Type`, `Width`, `Height`, `Lights`; `IAuraRgbLight.Color` with
  a 24-bit 0x00BBGGRR value on a device of a type in `domain.devices.DEVICE_TYPES`; `IAuraSyncDevice.Apply()` (at most
  one per device every 30 ms; the engine paces at 60 ms); `ReleaseControl(0)`. Never: the internal class `asus.aura`
  (AuraDevelopement) or any of its members (`SetMode`, `SetEnabled`, `Reset`, standby effects, the settable
  `LightCount`, `AURASetPriorityList`, `IAuraMbHal.SetBiosOnOff` / `SetBiosStandbyOnOff`), the undocumented IAuraSdk3
  members, the `Red` / `Green` / `Blue` puts, the Aura Game SDK REST server, OpenRGB, USB / HID / WinUSB / SMBus access,
  and stopping, restarting or reconfiguring Armoury Crate or its services. Do not widen the gate without a source in
  docs/protocol.md, simulator support, tests, and a try on real hardware with the user present.
- **Control.** Take control only on a user gesture (a press, a turn, the property inspector's find button); hand it
  back on the Release key, when the plugin ends, and after a failure. Nothing is saved to the hardware. One program
  of this plugin holds the lighting at a time: the control lock (`adapters/aura/lock.py`, a named mutex on Windows)
  is taken before the class is created and given back after `ReleaseControl`, on the SDK worker thread.
- **Real hardware.** Tests never create the SDK object. On a real PC, only `doctor`, the dry run and the read-only
  probes may run without the user; anything that takes control (`list`, `set`, `effect`, `release`, the plugin's
  gestures) runs only with the user present and agreeing (docs/hardware-test.md).
- **MiraBox Stream Dock.** Do not copy into its plugins folder, quit it or restart it unless the user asks.
- **Secrets.** Never read, print or copy any `.env` file.
- **Language.** Code, comments, docstrings, docs, commit messages and UI strings are in English. Write "MiraBox
  Stream Dock" in prose. Name ASUS and Aura only descriptively; no logos.
- **Style.** Python 3.12, ruff (line length 120). Keep modules small and typed. Actions are registered explicitly in
  `adapters/streamdock/actions/__init__.py`; lazy imports are listed as hidden imports in the specs.
- **Tests.** Organised by layer (`tests/domain`, `tests/application` with the fakes in `tests/application/fakes.py`,
  `tests/adapters/*` on the simulator and fake COM objects, `tests/e2e`). Every behaviour change comes with tests that
  run without hardware. `uv run pytest -q` (branch coverage at least 95 %; it is 100 %) and ruff must pass.
  `aura_api.py` and `windows_probe.py` are left out of coverage; `tests/adapters/aura/test_windows_live.py` runs them
  on Windows, reading only.
- **Pictures.** Change drawing only in `adapters/render`; regenerate `static/img`, `design/final` and `docs/images`
  with the scripts and commit them. Keys stay white-only; the control bar's default theme is white (mono).
- **Versions.** `pyproject.toml`, `manifest.json` and `src/asus_aura/_version.py` carry the same version
  (`tests/test_versions.py`). Add a `CHANGELOG.md` entry for user-visible changes. Action UUIDs never change.
- **Threads.** COM calls happen only on the `aura-sdk` worker thread of `ComAuraSdk`; SDK calls from the plugin go
  through the engine's worker. Do not call the SDK from event handlers directly.

## Gotchas

- WSL cannot reach the Aura SDK (COM, Windows only): run the Windows-side checks with the Windows uv (see
  docs/development.md).
- ASUS documents that `SwitchMode` must come before every other call, so even listing the devices takes control
  from Armoury Crate.
- The SDK cannot tell what Armoury Crate shows: before the first gesture the plugin shows `RELEASED`, and its own
  look starts white unless a preset sets it.
- Stream Dock must be quit before replacing `AsusAura.exe`, and only reads the manifest at start-up.
- The packaged plugin has no console (`console=False`); logs go to `logs/plugin.log` next to the executable.
- `setImage` has no state field, so the actions resend the whole picture when anything changes.
- Importing comtypes initialises COM in the importing thread: import `aura_api` only from the SDK worker (or a
  short-lived command such as `doctor`).
