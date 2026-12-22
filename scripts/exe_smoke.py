"""Run the end-to-end scenarios (tests/e2e/test_e2e.py) against the packaged exe instead of main.py.

    uv run python scripts/exe_smoke.py [path/to/AsusAura.exe]

1. The simulated SDK: keys and knobs appear, a knob turn takes control, an effect runs, the property inspector finds
   the devices, the Release key hands the lights back, and the process ends when the connection closes.
2. The simulated SDK with this system's real availability probes (reads only: the registry and LightingService's
   state; no SDK object is created). This shows that the frozen exe loads its Windows probes.
3. `AsusAura.exe --self-check`: the exe loads its COM binding (comtypes and the static interfaces) and, where the
   Aura SDK is installed, its declarations match the installed type library (read as data; nothing is created).

Needs no hardware and passes on a machine without Armoury Crate. Fails if PyInstaller left out a module the plugin
loads at run time.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import tests.e2e.test_e2e as e2e  # noqa: E402


def main() -> int:
    exe = (Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "AsusAura.exe").resolve()
    if not exe.exists():
        print(f"{exe} not found: build it first (uv run pyinstaller --noconfirm main.spec)", file=sys.stderr)
        return 2

    def command(port: int) -> list[str]:
        return [str(exe), *e2e.plugin_command(port)[2:]]

    e2e.scenario(command, cwd=exe.parent)
    print("exe end-to-end (simulated SDK): OK")
    e2e.status_check(command, cwd=exe.parent)
    print("exe status probes (real system, read only): OK")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / "self-check.json"
        code = subprocess.run([str(exe), "--self-check", str(out)], timeout=120).returncode
        report = json.loads(out.read_text(encoding="utf-8"))
    binding = report["binding"]
    assert code == 0 and binding["loaded"], report  # comtypes and the interfaces are in the exe
    assert binding["matches"] is not False, report  # where the SDK is installed, the layout matches
    state = "ready" if report["availability"]["ok"] else "the Aura SDK is not usable here"
    print(f"exe COM binding (read only): OK ({state})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
