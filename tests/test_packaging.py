"""The release packaging script (scripts/package.py): the Windows plugin zip and the Windows command line zip."""

from __future__ import annotations

import ast
import importlib.util
import json
import re
import stat
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("package", ROOT / "scripts" / "package.py")
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)

PLUGIN = package.PLUGIN


@pytest.fixture
def repo(tmp_path) -> Path:
    """A repository with the files packaging reads, all at version 1.2.3."""
    root = tmp_path / "repo"
    (root / PLUGIN / "static" / "img").mkdir(parents=True)
    (root / PLUGIN / "logs").mkdir()
    (root / PLUGIN / "propertyInspector").mkdir()
    (root / "src" / "asus_aura").mkdir(parents=True)
    (root / "pyproject.toml").write_text('[project]\nname = "asus-aura-plugin"\nversion = "1.2.3"\n', "utf-8")
    manifest = {"Version": "1.2.3", "CodePath": package.EXE, "CodePathWin": package.EXE}
    (root / PLUGIN / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (root / PLUGIN / "static" / "img" / "plugin.png").write_bytes(b"\x89PNG")
    (root / PLUGIN / "propertyInspector" / "key.html").write_text("<html></html>", encoding="utf-8")
    (root / PLUGIN / "logs" / "plugin.log").write_text("a log", encoding="utf-8")
    (root / "src" / "asus_aura" / "_version.py").write_text('VERSION = "1.2.3"\n', encoding="utf-8")
    (root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (root / "THIRD_PARTY_NOTICES.md").write_text("# Third-party notices\n", encoding="utf-8")
    return root


@pytest.fixture
def exe(tmp_path) -> Path:
    path = tmp_path / "dist" / package.EXE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"MZ plugin")
    return path


@pytest.fixture
def cli_exe(tmp_path) -> Path:
    path = tmp_path / "dist" / f"{package.CLI}.exe"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"MZ command line")
    return path


@pytest.fixture
def licences(tmp_path) -> Path:
    path = tmp_path / "dist" / "THIRD_PARTY_LICENSES.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("Third-party licences of the ASUS Aura Plugin 1.2.3 binaries for windows-x86_64\n...\n\n\n")
    return path


def mode(info: zipfile.ZipInfo) -> int:
    return stat.S_IMODE(info.external_attr >> 16)


# --- versions ----------------------------------------------------------------------------------------------------


def test_versions_agree(repo):
    assert package.versions(repo) == {"pyproject.toml": "1.2.3", "manifest.json": "1.2.3", "_version.py": "1.2.3"}
    assert package.check_version(None, repo) == package.check_version("v1.2.3", repo) == "1.2.3"


def test_wrong_tag_fails(repo):
    with pytest.raises(SystemExit, match="tag v9.9.9 does not match version 1.2.3"):
        package.check_version("v9.9.9", repo)


@pytest.mark.parametrize(
    ("path", "content"),
    [
        (f"{PLUGIN}/manifest.json", '{"Version": "0.0.0-other"}'),
        ("src/asus_aura/_version.py", 'VERSION = "1.2.4"\n'),
        ("src/asus_aura/_version.py", "no version here\n"),
    ],
)
def test_disagreeing_files_fail(repo, path, content):
    (repo / path).write_text(content, encoding="utf-8")
    with pytest.raises(SystemExit, match="mismatch"):
        package.check_version(None, repo)


def test_the_repository_versions_agree():
    """pyproject.toml, manifest.json and src/asus_aura/_version.py of this repository (the release build checks
    them against the tag)."""
    found = package.versions()
    assert len(set(found.values())) == 1, found


# --- the plugin zip ----------------------------------------------------------------------------------------------


def test_the_plugin_zip_has_the_folder_the_exe_and_the_licences(repo, exe, licences, tmp_path):
    out = package.package_plugin(exe, tmp_path / "out" / f"{PLUGIN}.zip", licences, repo)
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        assert names == {
            f"{PLUGIN}/manifest.json",
            f"{PLUGIN}/static/img/plugin.png",
            f"{PLUGIN}/propertyInspector/key.html",
            f"{PLUGIN}/{package.EXE}",
            f"{PLUGIN}/LICENSE",
            f"{PLUGIN}/THIRD_PARTY_NOTICES.md",
            f"{PLUGIN}/THIRD_PARTY_LICENSES.txt",
        }  # no logs, and nothing for macOS
        assert z.read(f"{PLUGIN}/{package.EXE}") == b"MZ plugin"
        assert z.read(f"{PLUGIN}/LICENSE") == (repo / "LICENSE").read_bytes()
        text = z.read(f"{PLUGIN}/THIRD_PARTY_LICENSES.txt").decode()
        assert text.startswith("Third-party licences of the ASUS Aura Plugin") and text.endswith("...\n")
        for info in z.infolist():  # readable by everyone after unzipping
            assert mode(info) == (0o755 if info.filename.endswith(".exe") else 0o644), info.filename


def test_the_plugin_zip_needs_the_exe(repo, licences, tmp_path):
    with pytest.raises(SystemExit, match="not found: build it first"):
        package.package_plugin(tmp_path / "nope.exe", tmp_path / "out.zip", licences, repo)


def test_the_full_licence_texts_of_the_windows_build_are_required(repo, exe, cli_exe, tmp_path):
    with pytest.raises(SystemExit, match="give --licenses"):
        package.package_plugin(exe, tmp_path / "p.zip", None, repo)
    with pytest.raises(SystemExit, match="not found: run scripts/licenses.py"):
        package.package_plugin(exe, tmp_path / "p.zip", tmp_path / "nope.txt", repo)
    other = tmp_path / "other.txt"
    other.write_text("Third-party licences of the ASUS Aura Plugin 1.2.3 binaries for linux-x86_64\n")
    with pytest.raises(SystemExit, match="not the licence file of the Windows binaries"):
        package.package_plugin(exe, tmp_path / "p.zip", other, repo)
    with pytest.raises(SystemExit, match="give --licenses"):
        package.package_cli(cli_exe, tmp_path, "1.2.3", None, repo)
    assert not (tmp_path / "p.zip").exists()


# --- the command line zip ----------------------------------------------------------------------------------------


def test_the_command_line_zip(repo, cli_exe, licences, tmp_path):
    out = package.package_cli(cli_exe, tmp_path / "out", "1.2.3", licences, repo)
    assert out.name == "asus-aura-1.2.3-windows-x86_64.zip"
    folder = "asus-aura-1.2.3-windows-x86_64"
    with zipfile.ZipFile(out) as z:
        assert set(z.namelist()) == {
            f"{folder}/asus-aura.exe",
            f"{folder}/README.txt",
            f"{folder}/LICENSE",
            f"{folder}/THIRD_PARTY_NOTICES.md",
            f"{folder}/THIRD_PARTY_LICENSES.txt",
        }
        assert z.read(f"{folder}/asus-aura.exe") == b"MZ command line"
        readme = z.read(f"{folder}/README.txt").decode()
        assert readme.startswith("asus-aura 1.2.3 (windows-x86_64)") and "Not affiliated with ASUS or MiraBox" in readme
        assert "Armoury Crate" in readme
        assert mode(z.getinfo(f"{folder}/README.txt")) == 0o644


def test_the_command_line_zip_needs_the_binary(repo, licences, tmp_path):
    with pytest.raises(SystemExit, match="not found: build it first"):
        package.package_cli(tmp_path / "nope.exe", tmp_path, "1.2.3", licences, repo)


# --- the command ---------------------------------------------------------------------------------------------------


def test_main_packages_both_and_checks_the_tag(repo, exe, cli_exe, licences, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(package, "ROOT", repo)
    plugin = tmp_path / "out" / f"{PLUGIN}.zip"
    common = ["--licenses", str(licences), "--check-tag", "v1.2.3"]
    assert package.main(["plugin", "--exe", str(exe), "--out", str(plugin), *common]) == 0
    assert plugin.is_file() and "version 1.2.3" in capsys.readouterr().out
    assert package.main(["cli", "--binary", str(cli_exe), "--out-dir", str(tmp_path / "out"), *common]) == 0
    assert (tmp_path / "out" / "asus-aura-1.2.3-windows-x86_64.zip").is_file()
    with pytest.raises(SystemExit, match="does not match"):
        package.main(["cli", "--binary", str(cli_exe), "--licenses", str(licences), "--check-tag", "v2.0.0"])
    assert package.main(["plugin", "--exe", str(exe), "--licenses", str(licences)]) == 0
    assert (repo / "dist" / f"{PLUGIN}.zip").is_file()  # the default place


# --- the files of this repository that packaging relies on -------------------------------------------------------


def test_the_manifest_names_the_packaged_exe_and_windows_only():
    manifest = json.loads((ROOT / PLUGIN / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["CodePathWin"] == package.EXE
    assert manifest.get("CodePath", package.EXE) == package.EXE
    assert "CodePathMac" not in manifest  # the Aura SDK exists only on Windows
    assert {o["Platform"] for o in manifest["OS"]} == {"windows"}


def test_the_notices_name_what_the_binaries_bundle_and_what_they_do_not():
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    for named in (
        "MiraboxSpace",
        "comtypes",
        "Pillow",
        "websocket-client",
        "Apache-2.0",
        "OpenSSL",
        "PyInstaller",
        "Python Software Foundation",
        "Microsoft Visual C++",
        "THIRD_PARTY_LICENSES.txt",
        "Aura SDK",
        "not redistributed",
    ):
        assert named in notices, named
    for linux_only in ("hidapi", "libusb", "libudev", "src.rpm", "AlmaLinux"):
        assert linux_only not in notices, linux_only


def is_ucrt_of(spec_file: str):
    """The spec's is_ucrt(dest), compiled on its own (a spec needs PyInstaller's globals to run as a whole)."""
    tree = ast.parse((ROOT / spec_file).read_text(encoding="utf-8"))
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "is_ucrt"]
    assert functions, f"{spec_file} defines no is_ucrt(dest)"
    namespace = {"re": re}
    exec(compile(ast.Module(body=functions, type_ignores=[]), spec_file, "exec"), namespace)
    return namespace["is_ucrt"]


@pytest.mark.parametrize("spec_file", ["main.spec", "cli.spec"])
def test_the_specs_leave_the_universal_c_runtime_out(spec_file):
    """The Universal C run-time ships with Windows 10 and later; a PATH folder (a JDK) must not add it, and
    scripts/licenses.py refuses it."""
    is_ucrt = is_ucrt_of(spec_file)
    for name in (
        "api-ms-win-core-console-l1-1-0.dll",
        "API-MS-Win-CRT-Runtime-l1-1-0.dll",
        "ucrtbase.dll",
        "x\\ucrtbase.dll",
    ):
        assert is_ucrt(name), name
    for name in ("VCRUNTIME140.dll", "python312.dll", "libcrypto-3-x64.dll", "PIL\\_imaging.cp312-win_amd64.pyd"):
        assert not is_ucrt(name), name
    assert "a.binaries = [b for b in a.binaries if not is_ucrt(b[0])]" in (ROOT / spec_file).read_text("utf-8")
