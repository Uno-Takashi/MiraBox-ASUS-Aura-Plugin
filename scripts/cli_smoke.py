"""Run the built command line against the simulator, a dry run and the read-only doctor: a smoke test of the
PyInstaller build.

    uv run python scripts/cli_smoke.py [path/to/asus-aura.exe]

Needs no hardware and passes on a machine without Armoury Crate. Fails if the binary does not start, PyInstaller
left out a module, or an exit code is wrong. Nothing here creates an Aura SDK object: the simulator replaces the
SDK, the dry run only prints the calls, and `doctor` reads the registry, LightingService's state and the installed
type library (as data). It shows that the frozen binary loads its COM binding (comtypes and the static interfaces).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    exe = (Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "asus-aura.exe").resolve()
    if not exe.exists():
        print(f"{exe} not found: build it first (uv run pyinstaller --noconfirm cli.spec)", file=sys.stderr)
        return 2
    env = {k: v for k, v in os.environ.items() if k != "ASUS_AURA_SIMULATOR"}

    def run(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=120, env=env)

    def sim(*args: str) -> subprocess.CompletedProcess:
        return run("--simulator", *args)

    checks = [
        ("version", run("--version"), 0),
        ("list", sim("list", "--json"), 0),
        ("set", sim("set", "#b44dff", "--brightness", "60", "--json"), 0),
        ("refused", sim("set", "red"), 6),
        ("effect", sim("effect", "rainbow", "--seconds", "0.3", "--json"), 0),
        ("release", sim("release"), 0),
        ("dry run (real availability, read only)", run("--dry-run", "set", "#00ff00"), 0),
        ("doctor (real system, read only)", run("doctor", "--json"), None),
    ]
    failed = False
    for name, result, want in checks:
        ok = result.returncode == want if want is not None else result.returncode in (0, 3)
        failed |= not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}: exit {result.returncode} {result.stdout.strip()[:80]!r}")
        if not ok:
            print(result.stderr, file=sys.stderr)
    if not failed:
        assert [d["label"] for d in json.loads(checks[1][1].stdout)] == ["MAINBOARD", "LED STRIP"]
        look = json.loads(checks[2][1].stdout)["look"]
        assert (look["color"], look["brightness"]) == ("#B44DFF", 60), look
        assert json.loads(checks[4][1].stdout)["frames"] >= 2
        assert "IAuraSdk2.SwitchMode()" in checks[6][1].stdout and "ReleaseControl(0)" in checks[6][1].stdout
        doctor = json.loads(checks[7][1].stdout)
        assert doctor["binding"]["loaded"], doctor  # comtypes and the interfaces are in the binary
        assert doctor["binding"]["matches"] is not False, doctor  # where the SDK is installed, the layout matches
        state = "ready" if doctor["ok"] else doctor["availability"]["reason"]
        print(f"note: the Aura SDK here: {state}")
        print("command line smoke test: OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
