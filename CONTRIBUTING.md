# Contributing

Thanks for helping! Issues and pull requests are welcome.

## Reporting a device or a problem

Open an issue with:

- the motherboard model and the other Aura devices the plugin or the command line lists (name, type, number of
  LEDs),
- the Windows version, the MiraBox Stream Dock device and software version, the Armoury Crate version and the
  version of "ASUS Aura SDK" (Settings > Apps > Installed apps),
- what you expected and what the lights and the key or knob did,
- the end of `%APPDATA%\HotSpot\StreamDock\plugins\com.unotakashi.asusaura.sdPlugin\logs\plugin.log`, or what the
  command line printed.

A report that an untested setup works (another motherboard, Aura graphics cards, memory or peripherals, several
devices at once) is just as useful as a bug report.

## Pull requests

1. `uv sync`, then make your change with tests. No hardware and no Windows are needed: use the simulated Aura SDK
   (`ASUS_AURA_SIMULATOR=1`, which the Dev Container sets) and the in-memory fakes in `tests/`. Keep the dependency
   rule of the layers (AGENTS.md).
2. `uv run pytest -q`, `uv run ruff check .` and `uv run ruff format --check .` must pass. CI also runs the tests on
   Windows and builds and smoke-tests both binaries there.
3. If you changed the pictures, run `scripts/make_images.py` and `scripts/screenshots.py` and commit the PNGs.
4. Add a line to `CHANGELOG.md` under *Unreleased* for user-visible changes.
5. Write code, comments and docs in English.

Only the documented Aura SDK calls that AGENTS.md lists are ever made; the domain's write gate refuses the rest. A
new call needs a source in ASUS's Aura SDK documentation
(<https://www.asus.com/microsite/aurareadydevportal/index.html>), simulator support, tests, and a try on real
hardware with the owner present. Changes that use ASUS's internal `asus.aura` class or the undocumented IAuraSdk3
members, talk to the lighting controllers directly (USB, HID, SMBus), stop or reconfigure Armoury Crate or its
services, or save anything to a controller are not accepted.
