# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

The first version, 0.1.0, not yet released.

### Added

- A MiraBox Stream Dock plugin for ASUS Aura lighting through ASUS's Aura SDK (COM class `aura.sdk.1`, installed by
  Armoury Crate), Windows only:
  - keys: Lighting On / Off, Lighting Preset (colour, effect, brightness, speed, caption), Lighting Effect (the next
    effect), Back to Armoury Crate (`ReleaseControl`);
  - knobs: brightness (press: on / off), colour round the colour wheel (press: white and back), effect (turn to
    choose, press to show), in control-bar layout A with three themes (white, the lighting colour, coloured states);
  - every device the SDK lists, or one device per action; devices of types ASUS does not document are never written.
- Software effects drawn by the plugin: breathing, colour cycle and rainbow (slow, normal, fast), one frame about
  every 60 ms while the plugin holds control.
- Control is taken only on a press or turn and handed back on Back to Armoury Crate, when Stream Dock ends the
  plugin, and after a failure. A write gate names every allowed SDK call and refuses the rest.
- `asus-aura`, a command line for Windows: `doctor` (reads only), `list`, `set`, `off`, `effect` (measures the
  writes and the CPU use), `release`, with `--dry-run`, `--simulator`, JSON output and clear exit codes.
- A Python library: `open_session()`, `availability()`, `preset()` and the domain types.
- The "led" dot-matrix icons the user chose, drawn by the plugin; the design rounds are kept in `docs/design/`.

### Not yet verified

- Real Aura hardware and a real Stream Dock: the first session follows `docs/hardware-test.md`.
