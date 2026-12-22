"""The adapters: everything that touches the outside world.

- `aura`: ASUS's Aura SDK through COM (Windows), the read-only availability probes, the dry run, and the
  "not supported" stand-in elsewhere; each implements the application's `AuraSdk` port behind the write gate
- `simulator`: simulated Aura devices behind the same port, for the tests, the end-to-end runs and trying it out
- `render`: the pictures (Pillow), from plain view models
- `streamdock`: the MiraBox Stream Dock plugin runtime, the key and knob controllers and their presenter
- `cli`: the `asus-aura` command line
"""
