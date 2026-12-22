"""Package the release files into dist/ (Windows only: the plugin and the command line drive ASUS's Aura SDK).

    uv run python scripts/package.py plugin --exe dist/AsusAura.exe --licenses dist/THIRD_PARTY_LICENSES.txt
    uv run python scripts/package.py cli --binary dist/asus-aura.exe --licenses dist/THIRD_PARTY_LICENSES.txt
    add --check-tag vX.Y.Z to either to fail unless the tag matches the project version

Every archive carries LICENSE, THIRD_PARTY_NOTICES.md and THIRD_PARTY_LICENSES.txt: the full licence texts of what
the binaries bundle, written by scripts/licenses.py after the Windows build.

plugin -> com.unotakashi.asusaura.sdPlugin.zip: the plugin folder (manifest, property inspector, images) with
          AsusAura.exe (CodePath / CodePathWin in the manifest), LICENSE, THIRD_PARTY_NOTICES.md and
          THIRD_PARTY_LICENSES.txt inside, ready to unpack into MiraBox Stream Dock's plugins folder.
cli    -> asus-aura-<version>-windows-x86_64.zip: the command line with README.txt, LICENSE,
          THIRD_PARTY_NOTICES.md and THIRD_PARTY_LICENSES.txt.

There is no macOS plugin binary and no macOS or Linux command line: the Aura SDK exists only on Windows.
The project version must agree in pyproject.toml, the manifest and src/asus_aura/_version.py.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "com.unotakashi.asusaura.sdPlugin"
EXE = "AsusAura.exe"
CLI = "asus-aura"
PLATFORM = "windows-x86_64"
LICENSE_FILES = ("LICENSE", "THIRD_PARTY_NOTICES.md")
LICENSES_NAME = "THIRD_PARTY_LICENSES.txt"
CLI_README = """asus-aura {version} ({platform})

The command line of the unofficial ASUS Aura plugin for MiraBox Stream Dock: it controls the
lighting of ASUS Aura devices through ASUS's Aura SDK, which Armoury Crate installs (Windows
only). Not affiliated with ASUS or MiraBox.

While a command holds the lighting, Armoury Crate's own effect pauses; handing control back
(or a reboot) brings the Armoury Crate profile back. Nothing is saved to the lighting controllers.

    asus-aura --help
    asus-aura --version

Documentation: https://github.com/Uno-Takashi/MiraBox-ASUS-Aura-Plugin#command-line
"""


def versions(root: Path = ROOT) -> dict[str, str]:
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    manifest = json.loads((root / PLUGIN / "manifest.json").read_text(encoding="utf-8"))["Version"]
    version_file = (root / "src" / "asus_aura" / "_version.py").read_text(encoding="utf-8")
    match = re.search(r'^(?:__version__|VERSION)\s*=\s*"([^"]+)"', version_file, re.M)
    return {"pyproject.toml": project, "manifest.json": manifest, "_version.py": match.group(1) if match else "?"}


def check_version(tag: str | None, root: Path = ROOT) -> str:
    """The project version; raises SystemExit when the files disagree or the tag does not match."""
    found = versions(root)
    if len(set(found.values())) != 1:
        raise SystemExit(f"version mismatch: {found}")
    version = found["pyproject.toml"]
    if tag and tag.removeprefix("v") != version:
        raise SystemExit(f"tag {tag} does not match version {version}")
    return version


def licence_texts(path: Path | None) -> bytes:
    """THIRD_PARTY_LICENSES.txt of an archive: the file scripts/licenses.py wrote for the Windows binaries."""
    if path is None:
        raise SystemExit("give --licenses: the full licence texts of the bundled software (scripts/licenses.py)")
    if not path.is_file():
        raise SystemExit(f"{path} not found: run scripts/licenses.py after the build")
    texts = path.read_bytes()
    if b"binaries for windows" not in texts.split(b"\n", 1)[0]:
        raise SystemExit(f"{path} is not the licence file of the Windows binaries (scripts/licenses.py)")
    return texts.rstrip() + b"\n"


def add(z: zipfile.ZipFile, name: str, data: bytes, mode: int = 0o644) -> None:
    """A file with explicit permissions: writestr with a bare name would make it 0600, unreadable for others."""
    info = zipfile.ZipInfo(name)
    info.external_attr = mode << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data)


def package_plugin(exe: Path, out: Path, licenses: Path | None, root: Path = ROOT) -> Path:
    if not exe.is_file():
        raise SystemExit(f"{exe} not found: build it first (uv run pyinstaller --noconfirm main.spec)")
    texts = licence_texts(licenses)
    out.parent.mkdir(parents=True, exist_ok=True)
    folder = root / PLUGIN
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob("*")):
            parts = path.relative_to(folder).parts
            if path.is_file() and "logs" not in parts and "__pycache__" not in parts:
                add(z, f"{PLUGIN}/{path.relative_to(folder).as_posix()}", path.read_bytes())
        for name in LICENSE_FILES:  # the binary bundles third-party code: its licences travel with it
            add(z, f"{PLUGIN}/{name}", (root / name).read_bytes())
        add(z, f"{PLUGIN}/{LICENSES_NAME}", texts)
        add(z, f"{PLUGIN}/{EXE}", exe.read_bytes(), 0o755)
    return out


def package_cli(binary: Path, out_dir: Path, version: str, licenses: Path | None, root: Path = ROOT) -> Path:
    if not binary.is_file():
        raise SystemExit(f"{binary} not found: build it first (uv run pyinstaller --noconfirm cli.spec)")
    texts = licence_texts(licenses)
    folder = f"{CLI}-{version}-{PLATFORM}"
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{folder}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        add(z, f"{folder}/{CLI}.exe", binary.read_bytes(), 0o755)
        add(z, f"{folder}/README.txt", CLI_README.format(version=version, platform=PLATFORM).encode())
        for name in LICENSE_FILES:
            add(z, f"{folder}/{name}", (root / name).read_bytes())
        add(z, f"{folder}/{LICENSES_NAME}", texts)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    plugin = sub.add_parser("plugin", help="the MiraBox Stream Dock plugin zip")
    plugin.add_argument("--exe", type=Path, required=True, help=f"the built {EXE}")
    plugin.add_argument("--out", type=Path, default=ROOT / "dist" / f"{PLUGIN}.zip")
    cli = sub.add_parser("cli", help="the command line zip")
    cli.add_argument("--binary", type=Path, required=True, help=f"the built {CLI}.exe")
    cli.add_argument("--out-dir", type=Path, default=ROOT / "dist")
    for p in (plugin, cli):
        p.add_argument("--check-tag", help="a release tag such as v0.1.0")
        p.add_argument("--licenses", type=Path, help=f"the {LICENSES_NAME} scripts/licenses.py wrote")
    args = ap.parse_args(argv)

    version = check_version(args.check_tag, ROOT)
    if args.what == "plugin":
        out = package_plugin(args.exe, args.out, args.licenses, ROOT)
    else:
        out = package_cli(args.binary, args.out_dir, version, args.licenses, ROOT)
    print(f"wrote {out} ({out.stat().st_size // 1024} KiB), version {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
