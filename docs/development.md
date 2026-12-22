# Development

## Set-up

This is the ASUS Aura Plugin for MiraBox Stream Dock (and its command line and library). The project uses
[uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
uv sync                 # create .venv with the runtime and dev dependencies
uv run pytest -q        # all tests with branch coverage (fails under 95 %), incl. end-to-end runs
uv run ruff check .     # lint
uv run ruff format .    # format
```

The tests need no hardware and no Aura SDK, and run on Linux, macOS and Windows. Everything that talks to the SDK
can use the simulator (`src/asus_aura/adapters/simulator/`): `SimulatedAuraSdk` holds `SimulatedDevice`s with LEDs,
refuses to list or write before `SwitchMode` (as ASUS documents), asks the write gate before every call (a refused
call raises `GateRefused`, so a test fails if the code ever makes one), paces `Apply()`, and shows Armoury Crate's
profile again after `ReleaseControl`. The COM adapter is tested with fake COM objects that record every member it
touches; the application with the in-memory fakes in `tests/application/fakes.py`.

The only code left out of coverage is the Windows-only binding: `adapters/aura/aura_api.py` (comtypes interface
declarations and the read-only layout check) and `adapters/aura/windows_probe.py` (registry, service control manager,
file version). `tests/adapters/aura/test_windows_live.py` runs both on Windows, reading only; it never creates an
SDK object.

### Dev Container

`.devcontainer/` sets up the same environment in a container (uv, Python, gh, Claude Code, rtk), with the host's
`~/.claude` and `~/.config/gh` mounted. There is no Aura SDK in a container, so it sets `ASUS_AURA_SIMULATOR=1`: the
plugin, the command line and the tests use the simulated devices there.

### Maintenance

`.claude/skills/maintenance/SKILL.md` is the runbook for periodic maintenance (security fixes first, then the Dev
Container, the pinned GitHub Actions, Python and the dependencies, the upstream Aura SDK and MiraboxSpace sources,
and an optional patch release). Claude Code runs it as `/maintenance`; it also works as a checklist by hand.

### Releasing with Claude Code

`.claude/skills/release/SKILL.md` is the runbook for publishing a version (see [Releasing](#releasing)). Claude Code
runs it as `/release` and asks before anything public happens.

## Layers and the dependency rule

```
domain  <-  application  <-  adapters  <-  composition roots
```

`tests/test_architecture.py` reads every module's imports and fails when an inner layer imports an outer one:

- `domain` imports only the standard library (no I/O, threads, clocks, COM, pictures or sockets);
- `application` imports the domain, `threading` and `time`, never an adapter or comtypes / ctypes / PIL / websocket;
- `adapters/render` imports neither the domain nor the application (it draws plain view models);
- `adapters/aura` and `adapters/simulator` import neither the Stream Dock nor the render adapters;
- only `adapters/aura/aura_api.py` imports comtypes, and only it and `windows_probe.py` use ctypes or the registry.

AGENTS.md has the map of every module.

## Running with the simulator

```bash
ASUS_AURA_SIMULATOR=1 uv run python cli.py list          # a motherboard and an LED strip
ASUS_AURA_SIMULATOR=multi uv run python cli.py list      # plus two DRAM modules and a device of an unknown type
uv run python cli.py --simulator effect rainbow --seconds 2
```

Other scenarios: `stopped` (LightingService not running), `missing` (no SDK), `refuse` (`SwitchMode` fails) and
`real-status` (simulated devices with this system's real, read-only availability probes). Unset, `""`, `0`, `false`,
`no` or `off` mean the real SDK; anything else is refused, so a typo never reaches the real lights.
`tests/e2e/test_e2e.py` starts the real plugin process against a fake MiraBox Stream Dock with `=1` and `=real-status`.

## Using the library

```python
from asus_aura import availability, open_session, parse_hex, preset

with open_session() as aura:
    devices = aura.devices()  # takes control (SwitchMode, Enumerate(0))
    aura.show(preset(parse_hex("#00ff88"), brightness=50), devices[0].id)
```

`open_session(sdk)` takes any implementation of the `AuraSdk` port, for example `asus_aura.adapters.simulator.build("1")`.

## The command line

`python cli.py` (or the built `asus-aura.exe`): `doctor` reads only; `list`, `set`, `off`, `effect` and `release` take
control and hand it back when they end. `--dry-run` prints the SDK calls a command would make, through the gate,
with simulated devices standing in for the real ones, and makes none. Exit codes are in the module docstring of
`src/asus_aura/adapters/cli/app.py`.

## Talking to the real SDK

WSL cannot reach the Aura SDK (COM exists only on Windows). Use the Windows uv from a Windows clone of the repository,
for example `C:\Users\<you>\source\MiraBox-ASUS-Aura-Plugin` cloned from the WSL repository with WSL's git:

```bash
git clone --branch <branch> ~/MiraBox-ASUS-Aura-Plugin /mnt/c/Users/<you>/source/MiraBox-ASUS-Aura-Plugin
cd /mnt/c/Users/<you>/source/MiraBox-ASUS-Aura-Plugin
uv.exe sync --frozen
uv.exe run --frozen pytest -q                   # with the Windows-only live tests (reads only)
uv.exe run --frozen python cli.py doctor        # reads only: registration, LightingService, binding, layout
uv.exe run --frozen python cli.py --dry-run set '#ff0000'
```

`doctor` and `--dry-run` only read. Everything else takes control of the lighting from Armoury Crate: run it only
with the owner present and agreeing, following [hardware-test.md](hardware-test.md). Never use the internal class
`asus.aura`, never touch the AURA LED Controller over USB, and never stop or reconfigure Armoury Crate or its services
(see AGENTS.md).

## Building

PyInstaller cannot cross-compile, and the plugin and the command line are Windows-only: build on Windows (or let CI
do it). From WSL, run the commands with `uv.exe` in the Windows clone above.

```bash
uv sync --frozen
uv run --frozen pyinstaller --noconfirm main.spec     # dist\AsusAura.exe (the plugin; no console window)
uv run --frozen python scripts/exe_smoke.py           # the end-to-end tests against the exe
uv run --frozen pyinstaller --noconfirm cli.spec      # dist\asus-aura.exe
uv run --frozen python scripts/cli_smoke.py           # the simulator, a dry run and doctor (reads only)
uv run --frozen python scripts/licenses.py --platform windows-x86_64 --build build/main --build build/cli \
    --out dist/THIRD_PARTY_LICENSES.txt               # the full licence texts of what the binaries bundle
uv run --frozen python scripts/package.py cli --binary dist/asus-aura.exe --licenses dist/THIRD_PARTY_LICENSES.txt
uv run --frozen python scripts/package.py plugin --exe dist/AsusAura.exe --licenses dist/THIRD_PARTY_LICENSES.txt
```

`exe_smoke.py` runs the simulated scenario (keys, knobs, an effect, the property inspector, the Release key, the
process ending with the connection), then the read-only check with the real availability probes, which shows that
the frozen exe loads its Windows probes, and then `AsusAura.exe --self-check <file>`, which shows that the exe
carries its COM binding and that the declarations match the installed SDK's type library (read as data). `cli_smoke.py` also runs `doctor`, which shows that comtypes and the
interface declarations are in the binary and, where Armoury Crate installed the SDK, that the declarations match its
type library. Neither creates an SDK object, and both pass on a machine without Armoury Crate (CI's runner).

`scripts/licenses.py` reads what PyInstaller bundled from its tables of contents (`build/*/PYZ-00.toc`,
`PKG-00.toc`) and writes the name, exact version and full licence text of each part; it fails when anything bundled
has no licence text. `packaging/licenses/` holds the upstream texts the build environment does not ship.

To try a build in Stream Dock (with the owner's consent): quit Stream Dock completely, unzip
`com.unotakashi.asusaura.sdPlugin.zip` into `%APPDATA%\HotSpot\StreamDock\plugins\`, start Stream Dock. New actions
and manifest changes are only read at start-up.

**macOS is not supported** and has no build: ASUS's Aura SDK exists only on Windows, and ASUS offers no Aura control
on macOS. A Stream Dock on a Mac cannot reach the lights of this Windows PC without a network service, which this
project does not provide (see docs/feasibility.md).

## Images

`scripts/make_images.py` draws everything in `com.unotakashi.asusaura.sdPlugin/static/img` and writes the icon
sources in `design/final/` from the same dot grids (`adapters/render/icons.py`); `scripts/screenshots.py` draws
`docs/images` through the real presenter. Run both after changing `src/asus_aura/adapters/render/` and commit the
results; CI fails when they are out of date.

## Releasing

1. Update the version in `pyproject.toml`, `com.unotakashi.asusaura.sdPlugin/manifest.json` **and**
   `src/asus_aura/_version.py` (and `uv lock`; `tests/test_versions.py` checks they agree), and complete the
   section in `CHANGELOG.md` (`## [x.y.z] - YYYY-MM-DD`).
2. Commit, then tag and push: `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. The release workflow (`release.yml`) runs the same lint, tests and image check as CI on the tagged commit
   (`test.yml`), builds and tests both binaries on Windows (`build.yml`), checks that the tag matches the versions,
   assembles the plugin zip, and publishes a GitHub release with the files, `SHA256SUMS.txt` and build provenance
   attestations, using the CHANGELOG section as the notes.
4. Check the release: the files are there, `sha256sum -c SHA256SUMS.txt` passes on a download, and
   `gh attestation verify <file> --repo Uno-Takashi/MiraBox-ASUS-Aura-Plugin` succeeds.
