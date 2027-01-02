"""The licence generator (scripts/licenses.py): what a build bundles -> name, exact version and full licence text.

The binaries are built on Windows only; these tests build nothing and run on Linux and Windows alike: they write
PyInstaller-like tables of contents that name files of this environment, or Windows file names laid onto this
interpreter's installation, and let files that do not exist here belong to installed distributions.
"""

from __future__ import annotations

import importlib.metadata as metadata
import importlib.util
import json
import platform
import re
import sys
from pathlib import Path

import PIL
import PIL._imaging
import pytest
import websocket

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("licenses", ROOT / "scripts" / "licenses.py")
licenses = importlib.util.module_from_spec(spec)
sys.modules["licenses"] = licenses  # dataclasses look their module up
spec.loader.exec_module(licenses)

BASE = Path(sys.base_prefix)
PIL_DIR = Path(PIL.__file__).parent
WS_DIR = Path(websocket.__file__).parent


def write_tocs(folder: Path, modules=(), binaries=()) -> Path:
    """PyInstaller-like tables of contents (the same literal format) naming files of this environment."""
    folder.mkdir(parents=True, exist_ok=True)
    pyz = ("PYZ-00.pyz", [(name, str(path), "PYMODULE") for name, path in modules])
    pkg = (
        "app.pkg",
        {"options": True},
        [("pyi-contents-directory _internal", "", "OPTION")] + [(n, str(p), k) for n, p, k in binaries],
    )
    (folder / "PYZ-00.toc").write_text(repr(pyz), encoding="utf-8")
    (folder / "PKG-00.toc").write_text(repr(pkg), encoding="utf-8")
    return folder


def plugin_like_build(tmp_path: Path) -> Path:
    imaging = Path(PIL._imaging.__file__)
    return write_tocs(
        tmp_path / "build",
        modules=[
            ("PIL.Image", PIL_DIR / "Image.py"),
            ("websocket", Path(websocket.__file__)),
            ("json", Path(json.__file__)),
            ("asus_aura", ROOT / "src" / "asus_aura" / "__init__.py"),
        ],
        binaries=[
            (f"PIL/{imaging.name}", imaging, "EXTENSION"),
            ("main.py", ROOT / "main.py", "PYSOURCE"),
        ],
    )


def by_name(components):
    return {c.name: c for c in components}


def owned(monkeypatch, files: dict[Path, str]) -> None:
    """Let files that do not exist here (the Windows builds of the wheels) belong to installed distributions."""
    real = licenses.owners()
    fake = {**real, **{licenses.norm(path): metadata.distribution(dist) for path, dist in files.items()}}
    monkeypatch.setattr(licenses, "owners", lambda: fake)


def fake_root(tmp_path: Path, title: str = "# ASUS Aura Plugin for MiraBox Stream Dock\n") -> Path:
    root = tmp_path / "repo"
    root.mkdir(parents=True)
    (root / "pyproject.toml").write_text('[project]\nname = "asus-aura-plugin"\nversion = "1.2.3"\n', "utf-8")
    if title is not None:
        (root / "README.md").write_text(title, encoding="utf-8")
    return root


# --- the generator on this environment -------------------------------------------------------------------------


def test_every_bundled_distribution_python_and_the_bootloader_get_their_texts(tmp_path):
    found = by_name(licenses.collect([plugin_like_build(tmp_path)]))
    python = found["Python"]
    assert python.version == platform.python_version()
    assert any("Python Software Foundation" in text for _, text in python.texts)
    assert any("OpenSSL" in text for _, text in python.texts)  # CPython's incorporated software
    pillow, ws = found["pillow"], found["websocket-client"]
    assert pillow.version == metadata.version("pillow") and "MIT-CMU" in pillow.texts[0][1]
    assert any(name.startswith("PIL/_imaging") for name in pillow.bundled)
    assert "Apache License" in ws.texts[0][1] and "PIL/Image.py" not in ws.bundled
    assert "wheel" in pillow.source and "pypi.org/project/pillow" in pillow.source
    bootloader = found["PyInstaller bootloader and run-time"]
    assert (
        bootloader.version == metadata.version("pyinstaller") and "GNU GENERAL PUBLIC LICENSE" in bootloader.texts[0][1]
    )
    assert not any("asus" in c.name.lower() for c in found.values())  # this project: LICENSE


def test_a_bundled_distribution_without_a_licence_fails(tmp_path, monkeypatch, capsys):
    build = plugin_like_build(tmp_path)
    original = licenses.licence_texts
    monkeypatch.setattr(licenses, "licence_texts", lambda d: [] if d.metadata["Name"] == "pillow" else original(d))
    with pytest.raises(licenses.MissingLicence, match="pillow .* has no licence file"):
        licenses.collect([build])
    assert licenses.main(["--build", str(build), "--out", str(tmp_path / "out.txt")]) == 1
    assert "licences: the bundled distribution pillow" in capsys.readouterr().err
    assert not (tmp_path / "out.txt").exists()


def test_an_unknown_native_library_fails(tmp_path):
    stray = tmp_path / "elsewhere" / "mystery.dll"
    stray.parent.mkdir()
    stray.write_bytes(b"MZ")
    build = write_tocs(tmp_path / "build", binaries=[("mystery.dll", stray, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="without a licence text"):
        licenses.collect([build])


def test_a_build_without_tables_of_contents_fails(tmp_path):
    with pytest.raises(licenses.MissingLicence, match="not found"):
        licenses.collect([tmp_path])
    with pytest.raises(licenses.MissingLicence, match="packaging/licenses/nope.txt"):
        licenses.text_of("nope.txt")


def test_licence_files_without_a_license_file_header():
    class Meta(dict):
        def get_all(self, key):
            return None

    class Fake:
        metadata = Meta(Name="fake")
        files = ["fake-1.0.dist-info/METADATA", "fake-1.0.dist-info/COPYING", "fake/__init__.py"]

        def read_text(self, name):
            return {"COPYING": "the text"}.get(name)

    assert licenses.licence_texts(Fake()) == [("COPYING", "the text")]


def test_the_licence_summary():
    class Meta(dict):
        def get_all(self, key):
            return ["License :: OSI Approved :: MIT License"] if key == "Classifier" else None

    class Fake:
        metadata = Meta()

    assert licenses.licence_summary(Fake()) == "MIT License"
    Fake.metadata = Meta(License="x " * 100)
    assert licenses.licence_summary(Fake()).endswith("...") and len(licenses.licence_summary(Fake())) <= 120


def test_python_components_follow_what_was_built_in_or_bundled(monkeypatch):
    found = by_name(licenses.python_components({"_lzma"}, ()))
    assert "XZ Utils (liblzma)" in found and "bzip2" not in found and "HACL*" not in found
    assert found["XZ Utils (liblzma)"].bundled == {"linked into Python (_lzma)"}
    found = by_name(licenses.python_components(set(), ("_sha2", "_md5")))
    assert found["HACL*"].bundled == {"linked into Python (_md5, _sha2)"}
    found = by_name(licenses.python_components({"_sqlite3"}, ()))
    assert re.fullmatch(r"\d+\.\d+\.\d+", found["SQLite"].version)  # the version the interpreter reports

    def broken():
        raise ImportError("no such module")

    item = licenses.Linked("Thing", ("_thing",), "MIT", ("hacl.txt",), "https://example.org", broken)
    monkeypatch.setattr(licenses, "LINKED", (item,))
    assert by_name(licenses.python_components({"_thing"}, ()))["Thing"].version.startswith("as built into Python")


def test_python_needs_its_licence(monkeypatch, tmp_path):
    monkeypatch.setattr(licenses.sysconfig, "get_paths", lambda: {"stdlib": str(tmp_path)})
    monkeypatch.setattr(licenses.sys, "base_prefix", str(tmp_path))
    with pytest.raises(licenses.MissingLicence, match="LICENSE.txt"):
        licenses.python_licence()


def test_the_versions_cpython_reports_for_what_it_incorporates():
    found = licenses.incorporated_versions()
    assert any(v.startswith("OpenSSL: ") for v in found) and any(v.startswith("expat: ") for v in found)


def test_render_and_main(tmp_path, monkeypatch):
    c = licenses.Component(
        "Thing", "1.0", "MIT", "https://example.org", [("LICENSE", "same")], {f"m{i}" for i in range(9)}
    )
    d = licenses.Component("Other", "2.0", "MIT", "https://example.org", [("COPYING", "same")])
    text = licenses.render([c, d], "windows-x86_64", "ASUS Aura Plugin", "1.2.3")
    assert text.startswith("Third-party licences of the ASUS Aura Plugin 1.2.3 binaries for windows-x86_64")
    assert "and 1 more" in text and "(the same text as given for Thing (LICENSE) above)" in text
    assert "ASUS's Aura SDK is not among them" in " ".join(text.split())  # the SDK Armoury Crate installs
    out = tmp_path / "dist" / "THIRD_PARTY_LICENSES.txt"
    monkeypatch.setattr(licenses, "project_info", lambda: ("ASUS Aura Plugin", "1.2.3"))
    assert licenses.main(["--build", str(plugin_like_build(tmp_path)), "--out", str(out)]) == 0
    written = out.read_text(encoding="utf-8")
    assert written.startswith("Third-party licences of the ASUS Aura Plugin 1.2.3 binaries for windows-x86_64\n")
    assert "pillow" in written and "PyInstaller bootloader" in written  # the default platform is the Windows build


def test_the_project_name_and_version(tmp_path):
    assert licenses.project_info(fake_root(tmp_path)) == ("ASUS Aura Plugin for MiraBox Stream Dock", "1.2.3")
    assert licenses.project_info(fake_root(tmp_path / "bare", title=None)) == ("asus-aura-plugin", "1.2.3")


def test_main_prints_every_problem(tmp_path, capsys):
    build = write_tocs(
        tmp_path / "build",
        binaries=[
            ("one.dll", tmp_path / "x" / "one.dll", "BINARY"),
            ("two.dll", tmp_path / "x" / "two.dll", "BINARY"),
        ],
    )
    assert licenses.main(["--build", str(build), "--out", str(tmp_path / "out.txt")]) == 1
    err = capsys.readouterr().err.splitlines()
    assert len(err) == 2 and all(line.startswith("licences: ") for line in err)


def test_an_unowned_file_in_the_repository_is_not_skipped(tmp_path):
    stray = ROOT / ".venv" / "Lib" / "unowned-library.dll"
    build = write_tocs(tmp_path / "build", binaries=[("unowned-library.dll", stray, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="unowned-library.dll"):
        licenses.collect([build])


def test_a_file_a_package_wrote_into_its_own_folder_belongs_to_it(tmp_path):
    """comtypes writes comtypes/gen/__init__.py at run time: it is not in its RECORD but it is comtypes'."""
    generated = PIL_DIR / "gen" / "__init__.py"
    stray = PIL_DIR.parent / "stray_module.py"  # site-packages itself: nobody's
    build = write_tocs(tmp_path / "build", modules=[("PIL.gen", generated)])
    assert "PIL.gen" in by_name(licenses.collect([build]))["pillow"].bundled
    build = write_tocs(tmp_path / "build2", modules=[("stray_module", stray)])
    with pytest.raises(licenses.MissingLicence, match="no installed distribution owns"):
        licenses.collect([build])


def test_the_package_folder_rule_is_only_for_python_modules_of_one_distribution(tmp_path, monkeypatch):
    """A native library a package folder holds outside its RECORD is nobody's; so is a module in a shared folder."""
    copy = WS_DIR / "libcrypto-copy-3-x64.dll"
    build = write_tocs(tmp_path / "build", binaries=[("websocket/libcrypto-copy-3-x64.dll", copy, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="libcrypto-copy-3-x64.dll"):
        licenses.collect([build])
    shared = licenses.norm(PIL_DIR)
    real = licenses.package_dirs()
    monkeypatch.setattr(
        licenses, "package_dirs", lambda: {**real, shared: real[shared] + [metadata.distribution("websocket-client")]}
    )
    build = write_tocs(tmp_path / "build2", modules=[("PIL.generated", PIL_DIR / "generated.py")])
    with pytest.raises(licenses.MissingLicence, match="no installed distribution owns"):
        licenses.collect([build])


# --- Windows builds ----------------------------------------------------------------------------------------------


def windows_entries():
    pyd = PIL_DIR / "_imaging.cp314-win_amd64.pyd"
    ft = PIL_DIR / "_imagingft.cp314-win_amd64.pyd"
    return (
        {pyd: "pillow", ft: "pillow"},
        [
            ("python314.dll", BASE / "python314.dll", "BINARY"),
            ("VCRUNTIME140.dll", BASE / "vcruntime140.dll", "BINARY"),
            ("VCRUNTIME140_1.dll", BASE / "vcruntime140_1.dll", "BINARY"),
            ("libcrypto-3-x64.dll", BASE / "DLLs" / "libcrypto-3-x64.dll", "BINARY"),
            ("libssl-3-x64.dll", BASE / "DLLs" / "libssl-3-x64.dll", "BINARY"),
            ("libffi-8.dll", BASE / "DLLs" / "libffi-8.dll", "BINARY"),
            ("_ssl.pyd", BASE / "DLLs" / "_ssl.pyd", "EXTENSION"),
            ("_ctypes.pyd", BASE / "DLLs" / "_ctypes.pyd", "EXTENSION"),  # comtypes
            ("_lzma.pyd", BASE / "DLLs" / "_lzma.pyd", "EXTENSION"),
            ("_bz2.pyd", BASE / "DLLs" / "_bz2.pyd", "EXTENSION"),
            ("_uuid.pyd", BASE / "DLLs" / "_uuid.pyd", "EXTENSION"),
            ("_zstd.pyd", BASE / "DLLs" / "_zstd.pyd", "EXTENSION"),
            ("PIL\\_imaging.cp314-win_amd64.pyd", pyd, "EXTENSION"),
            ("PIL\\_imagingft.cp314-win_amd64.pyd", ft, "EXTENSION"),  # FreeType, HarfBuzz, ... linked in
        ],
    )


def test_a_windows_build(tmp_path, monkeypatch):
    files, binaries = windows_entries()
    owned(monkeypatch, files)
    build = write_tocs(tmp_path / "build", modules=[("json", Path(json.__file__))], binaries=binaries)
    found = by_name(licenses.collect([build], builtins=("_sha2", "zlib")))
    assert set(found) == {
        "Python",
        "XZ Utils (liblzma)",
        "Zstandard (libzstd)",
        "bzip2",
        "zlib-ng",
        "HACL*",
        "pillow",
        "PyInstaller bootloader and run-time",
    }
    assert {"PIL\\_imaging.cp314-win_amd64.pyd", "PIL\\_imagingft.cp314-win_amd64.pyd"} <= found["pillow"].bundled


def test_a_windows_build_reports_every_library_without_a_licence(tmp_path, monkeypatch):
    files, binaries = windows_entries()
    owned(monkeypatch, files)
    jdk = tmp_path / "jdk" / "bin"
    binaries += [
        ("api-ms-win-core-console-l1-1-0.dll", jdk / "api-ms-win-core-console-l1-1-0.dll", "BINARY"),
        ("ucrtbase.dll", jdk / "ucrtbase.dll", "BINARY"),
        ("_tkinter.pyd", BASE / "DLLs" / "_tkinter.pyd", "EXTENSION"),
        ("tk86t.dll", BASE / "DLLs" / "tk86t.dll", "BINARY"),
        ("msvcp140.dll", tmp_path / "System32" / "msvcp140.dll", "BINARY"),
        ("tcl\\init.tcl", BASE / "tcl" / "tcl8.6" / "init.tcl", "DATA"),
    ]
    build = write_tocs(tmp_path / "build", binaries=binaries)
    with pytest.raises(licenses.MissingLicence) as e:
        licenses.collect([build])
    lines = str(e.value).splitlines()
    assert len(lines) == 6
    assert sum("Universal C run-time" in line for line in lines) == 2
    assert any("_tkinter extension" in line for line in lines) and any("tk86t.dll" in line for line in lines)
    assert any("msvcp140.dll" in line and "without a licence text" in line for line in lines)
    assert any("init.tcl" in line and "a data file of the Python installation" in line for line in lines)


def test_a_vc_runtime_from_outside_python_is_the_microsoft_runtime(tmp_path):
    dll = tmp_path / "System32" / "VCRUNTIME140.dll"
    dll.parent.mkdir()
    info = (0xFEEF04BD).to_bytes(4, "little") + (0x10000).to_bytes(4, "little")
    info += ((14 << 16) | 38).to_bytes(4, "little") + ((33135 << 16) | 0).to_bytes(4, "little")
    dll.write_bytes(b"MZ" + b"\0" * 100 + info + b"\0" * 40)
    component = licenses.native_component(dll)
    assert component.name == "Microsoft Visual C++ run-time" and component.version == "14.38.33135.0"
    assert "Microsoft Distributable Code" in component.texts[0][1]
    (tmp_path / "plain.dll").write_bytes(b"MZ")
    assert licenses.pe_version(tmp_path / "plain.dll") == ""
    assert licenses.native_component(tmp_path / "vcruntime140_1.dll").version == "not recorded in the library"
    build = write_tocs(tmp_path / "build", binaries=[("VCRUNTIME140.dll", dll, "BINARY")])
    assert "VCRUNTIME140.dll" in by_name(licenses.collect([build]))["Microsoft Visual C++ run-time"].bundled


def test_a_dll_a_wheel_vendors_needs_a_licence_that_covers_it(tmp_path, monkeypatch):
    """delvewheel puts the DLLs a wheel needs into <distribution>.libs: only Pillow's licence covers its own."""
    pillow_dll = PIL_DIR.parent / "pillow.libs" / "libwebp-7.dll"
    other_dll = PIL_DIR.parent / "websocket_client.libs" / "libfoo-1.dll"
    owned(monkeypatch, {pillow_dll: "pillow", other_dll: "websocket-client"})
    build = write_tocs(tmp_path / "build", binaries=[("pillow.libs\\libwebp-7.dll", pillow_dll, "BINARY")])
    assert "pillow.libs\\libwebp-7.dll" in by_name(licenses.collect([build]))["pillow"].bundled
    build = write_tocs(tmp_path / "build2", binaries=[("websocket_client.libs\\libfoo-1.dll", other_dll, "BINARY")])
    with pytest.raises(licenses.MissingLicence, match="libfoo-1.dll: a bundled native library without"):
        licenses.collect([build])


def test_files_of_the_python_installation():
    stdlib = licenses.norm(licenses.sysconfig.get_paths()["stdlib"])
    part = licenses.python_part
    assert part("json.py", "PYMODULE", stdlib, stdlib) == (None, None)
    assert part("x.txt", "DATA", licenses.norm(Path(stdlib) / "email" / "x.txt"), stdlib) == (None, None)
    assert part("tk.tcl", "DATA", licenses.norm(Path(stdlib) / "tkinter" / "tk.tcl"), stdlib)[0]
    assert part("x.dat", "DATA", licenses.norm(BASE / "share" / "x.dat"), stdlib)[0]
    assert part("_bisect.pyd", "EXTENSION", "", stdlib) == (None, "_bisect")
    assert part("_sqlite3.pyd", "EXTENSION", "", stdlib) == (None, "_sqlite3")
    assert part("python314.dll", "BINARY", "", stdlib) == (None, None)
    assert part("python3.dll", "BINARY", "", stdlib) == (None, None)
    assert part("VCRUNTIME140_1.dll", "BINARY", "", stdlib) == (None, None)
    assert part("LIBCRYPTO-3-X64.DLL", "BINARY", "", stdlib) == (None, None)  # Windows file names have no case
    assert part("sqlite3.dll", "BINARY", "", stdlib) == (None, "_sqlite3")
    assert part("tcl86t.dll", "BINARY", "", stdlib)[0]
    assert "not a standard extension module" in part("_mystery.pyd", "EXTENSION", "", stdlib)[0]


def test_standard_modules_that_link_code_without_a_text_here_are_refused(tmp_path):
    names = ("_tkinter", "_testcapi", "_ctypes_test", "xxlimited_35", "_xxsubinterpreters", "_testinternalcapi")
    binaries = [(f"{m}.pyd", BASE / "DLLs" / f"{m}.pyd", "EXTENSION") for m in names]
    with pytest.raises(licenses.MissingLicence) as e:
        licenses.collect([write_tocs(tmp_path / "build", binaries=binaries)])
    assert len(str(e.value).splitlines()) == len(names)


# --- the real file list of a Windows build with CI's interpreter ------------------------------------------------

# The files of the Python installation in the Windows binaries built with uv's CPython 3.12.16 (the interpreter
# .python-version pins for every CI run), relative to sys.base_prefix: kind, path. Taken from the plugin and command
# line archives of the sibling Corsair headset plugin's CI run 50919168678, which bundle the same Pillow,
# websocket-client and comtypes with the same interpreter; replace it with the list of this repository's own Windows
# build (pyi-archive_viewer on the CI artifact) when the interpreter or the bundled modules change.
WINDOWS_PYTHON_FILES = (
    ("BINARY", "DLLs/libcrypto-3-x64.dll"),
    ("BINARY", "DLLs/libffi-8.dll"),
    ("BINARY", "DLLs/libssl-3-x64.dll"),
    ("BINARY", "python314.dll"),
    ("BINARY", "vcruntime140.dll"),
    ("EXTENSION", "DLLs/_bz2.pyd"),
    ("EXTENSION", "DLLs/_ctypes.pyd"),
    ("EXTENSION", "DLLs/_decimal.pyd"),
    ("EXTENSION", "DLLs/_elementtree.pyd"),
    ("EXTENSION", "DLLs/_hashlib.pyd"),
    ("EXTENSION", "DLLs/_lzma.pyd"),
    ("EXTENSION", "DLLs/_queue.pyd"),
    ("EXTENSION", "DLLs/_socket.pyd"),
    ("EXTENSION", "DLLs/_ssl.pyd"),
    ("EXTENSION", "DLLs/_zstd.pyd"),
    ("EXTENSION", "DLLs/pyexpat.pyd"),
    ("EXTENSION", "DLLs/select.pyd"),
    ("EXTENSION", "DLLs/unicodedata.pyd"),
)
# sys.builtin_module_names of CPython 3.14.11 on Windows (PC/config.c)
WINDOWS_PYTHON_BUILTINS = (
    "_abc _ast _bisect _blake2 _codecs _codecs_cn _codecs_hk _codecs_iso2022 _codecs_jp _codecs_kr _codecs_tw "
    "_collections _contextvars _csv _datetime _functools _heapq _hmac _imp _interpchannels _interpqueues "
    "_interpreters _io _json _locale _lsprof _md5 _multibytecodec _opcode _operator _pickle _random _sha1 _sha2 "
    "_sha3 _signal _sre _stat _statistics _string _struct _suggestions _symtable _sysconfig _thread _tokenize "
    "_tracemalloc _types _typing _warnings _weakref _winapi array atexit binascii builtins cmath errno faulthandler "
    "gc itertools marshal math mmap msvcrt nt sys time winreg xxsubtype zlib"
).split()
# what the licence file lists for Python (and the bootloader every build has)
PYTHON_PARTS = {
    "Python",
    "HACL*",
    "XZ Utils (liblzma)",
    "Zstandard (libzstd)",
    "bzip2",
    "zlib-ng",
    "PyInstaller bootloader and run-time",
}


def test_the_real_windows_build_with_uvs_cpython(tmp_path):
    binaries = [(relative.rsplit("/", 1)[-1], BASE / relative, kind) for kind, relative in WINDOWS_PYTHON_FILES]
    build = write_tocs(tmp_path / "build", modules=[("json", Path(json.__file__))], binaries=binaries)
    found = by_name(licenses.collect([build], builtins=WINDOWS_PYTHON_BUILTINS))
    assert set(found) == PYTHON_PARTS
    assert found["HACL*"].bundled == {
        "linked into Python (_md5, _sha1, _sha2, _sha3, _blake2, _hmac)"
    }  # built in on Windows
    assert found["bzip2"].bundled == {"linked into Python (_bz2)"}


# --- the texts in packaging/licenses ---------------------------------------------------------------------------


def test_packaging_holds_exactly_the_texts_a_windows_build_can_need():
    """No text for a library only Linux or macOS builds bundle, and none missing for what the generator names."""
    named = {"cpython-incorporated.txt"}
    named |= {t for item in licenses.LINKED for t in item.texts}
    named |= {t for lib in licenses.NATIVE for t in lib.texts}
    present = {p.name for p in licenses.TEXTS.iterdir()}
    assert (
        present
        == named
        == {
            "bzip2.txt",
            "cpython-incorporated.txt",
            "hacl.txt",
            "msvc-runtime.txt",
            "sqlite.txt",
            "xz.txt",
            "zlib-ng.txt",
            "zstd.txt",
        }
    )
    for name in named:
        assert licenses.text_of(name).strip(), name
