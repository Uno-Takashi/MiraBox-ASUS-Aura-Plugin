"""The GitHub workflows: Windows builds only, and a release runs the same checks as CI before it publishes."""

from __future__ import annotations

import re
from pathlib import Path

WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
NAMES = ("build.yml", "ci.yml", "coverage.yml", "release.yml", "test.yml")


def text(name: str) -> str:
    return (WORKFLOWS / name).read_text(encoding="utf-8")


def job(workflow: str, name: str) -> str:
    """The lines of one job (from `  name:` to the next job)."""
    m = re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", text(workflow), re.M | re.S)
    assert m, f"no job {name} in {workflow}"
    return m.group(1)


def test_the_checks_are_one_reusable_workflow_on_linux():
    t = text("test.yml")
    assert "workflow_call:" in t and "runs-on: ubuntu-latest" in t
    for check in (
        "uv run ruff check .",
        "uv run ruff format --check .",
        "uv run pytest --cov",
        "scripts/make_images.py",
    ):
        assert check in t, check
    assert "scripts/screenshots.py" in t
    assert "git diff --exit-code -- com.unotakashi.asusaura.sdPlugin/static/img docs/images" in t


def test_ci_runs_the_checks_and_the_build():
    assert "uses: ./.github/workflows/test.yml" in job("ci.yml", "test")
    assert "coverage-comment: true" in job("ci.yml", "test")
    assert "uses: ./.github/workflows/build.yml" in job("ci.yml", "build")


def test_a_release_publishes_only_after_the_checks_and_the_build():
    assert "uses: ./.github/workflows/test.yml" in job("release.yml", "test")
    assert "tag: ${{ github.ref_name }}" in job("release.yml", "build")
    needs = re.search(r"needs:\s*\[([^\]]*)\]", job("release.yml", "publish"))
    assert needs and {n.strip() for n in needs.group(1).split(",")} == {"test", "build"}


def test_the_binaries_are_built_and_tested_on_windows_only():
    binaries = job("build.yml", "binaries")
    assert "runs-on: windows-latest" in binaries and "matrix" not in binaries
    steps = (
        "uv run pytest -q",
        "uv run pyinstaller --noconfirm main.spec",
        "uv run python scripts/exe_smoke.py",
        "uv run pyinstaller --noconfirm cli.spec",
        "uv run python scripts/cli_smoke.py",
        "scripts/licenses.py --platform windows-x86_64 --build build/main --build build/cli",
        "scripts/package.py cli --binary dist/asus-aura.exe",
    )
    at = [binaries.index(step) for step in steps]
    assert at == sorted(at)  # tested, built, smoke-tested, licences, then packaged
    for elsewhere in ("macos", "darwin", "linux-x86_64", "tar.gz", "CodePathMac", "--mac"):
        assert elsewhere not in text("build.yml") and elsewhere not in text("release.yml"), elsewhere


def test_the_build_writes_and_ships_the_full_licence_texts():
    binaries, package = job("build.yml", "binaries"), job("build.yml", "package")
    assert "--out dist/THIRD_PARTY_LICENSES.txt" in binaries
    assert binaries.count("--licenses dist/THIRD_PARTY_LICENSES.txt") == 1
    assert "scripts/package.py plugin --exe dist/AsusAura.exe" in package
    assert package.count("--licenses dist/THIRD_PARTY_LICENSES.txt") == 1
    # handed from the Windows build to the package job (a line of the upload's path list), and shipped only inside
    # the archives, like the sibling plugins: not a release asset of its own
    assert re.search(r"^ +dist/THIRD_PARTY_LICENSES\.txt$", binaries, re.M)
    assert not re.search(r"^ +dist/THIRD_PARTY_LICENSES\.txt$", package, re.M)


def test_no_source_packages_are_needed_on_windows():
    """The Linux builds needed the exact LGPL source packages; nothing the Windows build bundles does."""
    for name in NAMES:
        for linux_only in ("sources.py", "SOURCES-", ".src.rpm", "--sources"):
            assert linux_only not in text(name), (name, linux_only)


def test_the_tag_is_checked_against_the_versions_before_anything_is_packaged():
    for name in ("binaries", "package"):
        body = job("build.yml", name)
        assert "format('--check-tag {0}', inputs.tag)" in body and "$TAG_ARG" in body


def test_the_release_files_are_checksummed_attested_and_described():
    package, publish = job("build.yml", "package"), job("release.yml", "publish")
    files = ("com.unotakashi.asusaura.sdPlugin.zip", "asus-aura-*-windows-x86_64.zip")
    sums = next(line for line in package.splitlines() if "> SHA256SUMS.txt" in line)
    assert "THIRD_PARTY_LICENSES.txt" not in sums and "dist/THIRD_PARTY_LICENSES.txt" not in publish
    assert "| `THIRD_PARTY_LICENSES.txt` |" not in publish  # inside both zips, not attached on its own
    for f in files:
        assert f in sums, f
        assert f"dist/{f}" in package, f  # in the release-files artifact
        assert f"dist/{f}" in publish, f  # attested
        assert f"| `{f}` |" in publish, f  # in the release notes
    assert "dist/SHA256SUMS.txt" in package and "| `SHA256SUMS.txt` |" in publish
    assert publish.index("sha256sum -c SHA256SUMS.txt") < publish.index("gh release create")
    assert "Unofficial: not affiliated with ASUS or MiraBox." in publish


def test_every_action_is_pinned_to_a_commit():
    for name in NAMES:
        for line in text(name).splitlines():
            uses = re.search(r"uses:\s*(\S+)(.*)", line)
            if uses and not uses.group(1).startswith("./"):
                assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40}", uses.group(1)), (name, line)
                assert re.fullmatch(r"\s+# v\d+(\.\d+)*", uses.group(2)), (name, line)  # the version it is


def test_workflows_grant_nothing_by_default_and_checkouts_keep_no_credentials():
    for name in ("build.yml", "ci.yml", "coverage.yml", "release.yml"):
        assert "\npermissions: {}\n" in text(name), name
    for name in NAMES:
        t = text(name)
        assert t.count("uses: actions/checkout@") == t.count("persist-credentials: false"), name
