---
name: maintenance
description: Periodic maintenance of this repository. Fixes known vulnerabilities first, then updates the Dev Container, the GitHub Actions (pinned to commit SHAs), Python and the uv dependencies, fixes the code when an update breaks it, checks ASUS's Aura SDK documentation and the MiraboxSpace SDK for changes, and merges small pull requests once CI (tests on Linux and Windows, the Windows build) is green. Asks whether to publish a patch release afterwards. Use when asked for "maintenance", "update the dependencies", "security patches", "upgrade", or when called by bulk-maintenance.
---

# maintenance — security fixes, dependency and toolchain updates

Read [AGENTS.md](../../../AGENTS.md) first; its rules (lighting safety, the allowed Aura SDK calls, English, tests,
images, versions) apply here.

- Working directory `<W>` is `.maintenance/` at the repository root (git-ignored): notes, logs, worktrees.
- `<D>` is today's date (`date +%F`), used in branch names.
- **Ask** only where this file says **ask** (`AskUserQuestion`; when running as a bulk-maintenance subagent,
  stop there and return the question as "waiting for the user"). Decide everything else yourself and explain
  the decision in the pull request.
- Small pull requests, one per section below (§2–§5), Conventional Commits, never push to `main` directly.
  Always branch from a fresh `origin/main` (`git fetch origin` first).
- **Merging**: once every CI check is green, merge with `gh pr merge --merge`. Never merge red or undecided PRs.
- Only use versions published at least a day ago (`exclude-newer = "1 day"` in `pyproject.toml`, Dependabot
  `cooldown`).
- **Windows only**: the plugin and the command line drive ASUS's Aura SDK, a Windows COM server, so CI builds and
  smoke-tests the binaries on Windows only (`build.yml`); the tests themselves run on Linux and Windows. There are no
  macOS or Linux binaries to check.
- **Hardware**: a container or CI has no Aura SDK and no lighting. Never call the real SDK unless the user is at the
  machine and agreed (§7): even listing the devices takes control of the lighting and pauses Armoury Crate's effect.
  Never stop, restart or reconfigure Armoury Crate or its services. The simulator (`ASUS_AURA_SIMULATOR=1`, set in
  the Dev Container) covers everything else.

## 1. Prepare

1. `git status` must be clean on `main`; `git pull --ff-only`. If not clean, **ask** (do not touch it).
2. `mkdir -p .maintenance`.
3. Record the current state in `<W>/before.md`: `uv --version`, `uv run python --version`, `.python-version`,
   `uv tree --outdated --depth 1`, the feature versions in `.devcontainer/devcontainer-lock.json`, every `uses:`
   line in `.github/workflows/*.yml`, the MiraboxSpace SDK commit named in `THIRD_PARTY_NOTICES.md`, and the date
   and the SDK version of the last review of ASUS's Aura SDK documentation (from the previous `before.md`, or
   `docs/feasibility.md`).
4. Open pull requests: `gh pr list --state open`. Dependabot PRs are handled in the matching section (merge as
   is when CI is green; if your PR supersedes one, comment "included in #<yours>" and close it). Do not touch PRs
   opened by people.

## 2. Security first (`fix/security-<D>`)

1. Known vulnerabilities in the locked dependencies:
   ```bash
   uv export --frozen --no-hashes --no-emit-project --all-groups --format requirements-txt > .maintenance/req.txt
   uvx pip-audit -r .maintenance/req.txt
   ```
   If pip-audit stops with `PermissionError: <home>, writable by another user`, give it a private cache:
   `mkdir -p -m 700 .maintenance/xdg && XDG_CACHE_HOME=.maintenance/xdg XDG_DATA_HOME=.maintenance/xdg XDG_CONFIG_HOME=.maintenance/xdg uvx pip-audit -r .maintenance/req.txt`
   (and mention the home directory's permissions in the report). `comtypes` (and PyInstaller's `pywin32-ctypes`
   and `pefile`) are Windows-only dependencies: the export lists them with their markers; audit them too, since
   every shipped binary is a Windows one.
2. GitHub's view: `gh api repos/{owner}/{repo}/dependabot/alerts --jq '.[] | select(.state=="open") | [.security_advisory.severity, .dependency.package.name, .security_advisory.summary] | @tsv'`
   (if the API refuses, note it in the report).
3. Upgrade every package with a fix (`uv lock --upgrade-package <name>`), raise the lower bound in
   `pyproject.toml` when the fixed version needs it, run §4's checks, and merge this PR before anything else.
   A vulnerability without a fix: write it down for the report with what it affects (runtime code shipped in the
   binaries, or only development tools).

## 3. Dev Container and CI (`ci/maintenance-<D>`)

1. **Dev Container features**: update `.devcontainer/devcontainer-lock.json` (use the Dependabot devcontainers PR
   if there is one, else `devcontainer upgrade --workspace-folder .`). A new feature major: read its release
   notes and update `devcontainer.json`. A newer Ubuntu LTS tag of `mcr.microsoft.com/devcontainers/base` is a
   candidate too.
2. **GitHub Actions** are pinned to commit SHAs with the version in a comment. For each `uses:`, find the latest
   release (`gh api repos/<owner>/<action>/releases/latest --jq .tag_name`), resolve its commit (follow an
   annotated tag: `gh api repos/<o>/<a>/git/refs/tags/<tag>`, then `git/tags/<sha>` if the object is a tag), and
   update the SHA and the comment. Read the release notes for renamed inputs, and for changes on the
   `windows-latest` runner (the default shell is PowerShell there; the steps that expand `$TAG_ARG` use bash). Run
   `uvx --from actionlint-py actionlint .github/workflows/*.yml`; `tests/test_workflows.py` checks the pins.
3. **Merging**: no CI builds the Dev Container, and a container cannot rebuild itself.
   - Lockfile-only changes, feature minor/patch updates and Actions updates: merge when CI is green (CI runs the
     Linux tests and the whole Windows build, so the Actions themselves are exercised).
   - A base image or feature major goes in its own PR, merged only when `devcontainer build --workspace-folder
     <that branch's checkout>` passes on the host. If this session is inside the container, leave the PR open
     and list "rebuild the container to check, then merge" under follow-ups.

## 4. Python dependencies (`chore/deps-python-<D>`)

1. `uv lock --upgrade`, then `uv sync --frozen`. Raise the lower bounds in `pyproject.toml` to the versions you
   tested when a feature of the new version is used.
2. Majors deserve care:
   - **comtypes** (Windows only): the static interface definitions of the Aura SDK in
     `src/asus_aura/adapters/aura/aura_api.py`, COM initialisation on import (`sys.coinit_flags`), and the frozen
     binaries. CI's Windows job runs the Windows-only tests (`tests/adapters/aura/test_windows_live.py`, which
     create no SDK object) and the smoke tests of both binaries, which load the binding from the exe; wait for them.
   - **Pillow**: drawing or the built-in font may change, and so may the libraries its Windows wheel links in
     (they are listed in its licence file; update the Pillow row of `THIRD_PARTY_NOTICES.md` if the list changed).
     Run `scripts/make_images.py` and `scripts/screenshots.py`; if PNGs change, look at them (before/after) and
     commit the new ones in this PR.
   - **PyInstaller**: read the changelog for Windows (onefile, `console=False`, hidden imports, the bootloader) and
     for changes to its tables of contents (`build/*/PYZ-00.toc`, `PKG-00.toc`), which `scripts/licenses.py` reads.
   - **websocket-client**: the MiraBox Stream Dock runtime (`adapters/streamdock/runtime`) and the e2e test.
3. **Python patch version**: `.python-version` pins it (3.14.11), so local runs and every CI job use the same
   interpreter, and always uv's own build of it (`python-preference` in `pyproject.toml`). Move it to the newest 3.14.x uv offers (`uv python list 3.14`). The binaries are built on
   Windows only, so let CI's Windows build run `scripts/licenses.py` before merging (a new layout of the
   interpreter's files shows there as a failed licence step). If the build bundles other files of the Python
   installation than before, refresh `WINDOWS_PYTHON_FILES` in
   `tests/test_licenses.py` from that build (and `WINDOWS_PYTHON_BUILTINS` from CPython's `PC/config.c`):
   `gh run download <id> -n build-windows-x86_64 -D .maintenance/build`,
   then `uv run pyi-archive_viewer -r -b .maintenance/build/AsusAura.exe` lists what the exe carries.
4. **Python itself**: when a newer stable Python has been out for three months and comtypes, Pillow,
   websocket-client and PyInstaller support it, update `.python-version`, `requires-python`, ruff's
   `target-version`, the AGENTS.md/README mentions and the CI badge text in one PR. The texts in
   `packaging/licenses/` follow it too: `cpython-incorporated.txt` from the new `Doc/license.rst`, and a text and a
   `LINKED` row in `scripts/licenses.py` for every library the new Python links in (`PCbuild/get_externals.bat`).
5. Checks (fix until they all pass; fixing broken code belongs in this PR):
   ```bash
   uv run ruff check . && uv run ruff format --check .
   uv run pytest --cov                       # fails under the threshold in pyproject.toml (95 %)
   uv run python scripts/make_images.py && uv run python scripts/screenshots.py && git status --short
   uv run python cli.py --help               # the command line starts (the simulator needs ASUS_AURA_SIMULATOR=1)
   ```
   The Windows tests, builds and smoke tests are checked by CI (`build.yml`); wait for them to be green.

## 5. Upstream sources (report, do not adopt blindly)

1. **ASUS's Aura SDK documentation**: <https://www.asus.com/microsite/aurareadydevportal/index.html> and the pages
   the project relies on (installation, the IAuraSdk / IAuraSdk2 / IAuraSyncDevice / IAuraRgbLight interface
   pages, the tips page; the list is in `docs/feasibility.md`). Look for a new SDK version, changed or new members,
   new device types, changed advice on `SwitchMode`, `ReleaseControl` or the update rate, and any licence or terms
   ASUS publishes. Read for facts only (no ASUS code or logos are copied). Anything that would need a new call:
   describe it in the report and open an issue; adding it needs a source, simulator support, tests and a try on
   real hardware with the user present (AGENTS.md). The internal `asus.aura` class, the undocumented IAuraSdk3
   members, direct USB/HID/SMBus access and service control stay out of scope whatever the sources say.
2. **MiraboxSpace/StreamDock-Plugin-SDK**: commits to `SDPythonSDK/` and to the property inspector code since the
   commit named in `THIRD_PARTY_NOTICES.md`
   (`gh api "repos/MiraboxSpace/StreamDock-Plugin-SDK/commits?path=SDPythonSDK&since=<date>"`). Fixes relevant to
   `adapters/streamdock/runtime` or the property inspector may be ported in a PR (update the commit in
   THIRD_PARTY_NOTICES.md); manifest format changes (new keys, `Software.MinimumVersion`) are noted.

## 6. Final checks

1. On `main` with everything merged: `git pull --ff-only && uv sync --frozen`, then §4's checks.
2. Independent review: give the merged diffs to a `general-purpose` subagent without your conclusions and fix
   what it finds that is real (in a new PR).
3. Run §2's `pip-audit` again; anything high/critical left goes in the report.

## 7. Hardware smoke test (ask)

Only if a user is at the Windows PC with the Aura lighting: **ask** "Run a short check with your Aura lighting (the
command line on Windows lists the devices, then hands control back to Armoury Crate)?". From WSL, use the Windows
Python (`uv.exe run --frozen python cli.py ...`, see docs/development.md). Start with `doctor` (reads only: the SDK
registration, LightingService and the binding's layout). Listing the devices (`list`) takes control of the lighting
(Armoury Crate's effect pauses) and hands it back when the command ends; check with the user that the Armoury Crate
profile returned (if not, `release`). Follow docs/hardware-test.md. Never set a colour or an effect without the user agreeing to that exact
change, and never leave the lighting held.

## 8. Release (ask)

If the merged changes reach users (a security fix or an update of a dependency shipped in the binaries: comtypes,
Pillow, websocket-client, PyInstaller, or the Python patch version), **ask** "Publish v<next patch> with these
updates?". If yes, follow [the release skill](../release/SKILL.md) (`/release`) with the patch version already
chosen: the version bump PR, the tag, the release workflow, and the checks of the published files. Put its report
line in §9.

## 9. Report

End with this (when called by bulk-maintenance, put its summary first):

```markdown
## maintenance <D>
- Security: fixed <packages / none>; left <package, severity, why / none>
- Merged PRs: #<n> <title> …
- Left open: #<n> <title> — <reason>
- Versions: Python <a> → <b> · uv · comtypes · Pillow · PyInstaller · websocket-client (majors only) · Actions
- Upstream: Aura SDK docs <changes / none> · StreamDock SDK <new commits / none>
- Behaviour changes: <pictures, SDK calls, build output / none>
- Release: <v<x.y.z> published / not released (why)>
- Gates:
  | Check | Result |
  | --- | --- |
  | ruff · pytest --cov | PASS / FAIL |
  | images unchanged (or reviewed) | … |
  | CI: Windows tests, build and smoke tests | … |
  | devcontainer build (base image / feature major only) | … / SKIP |
  | hardware smoke test (with the user) | … / SKIP |
- Follow-ups for the user: <rebuild the container · hardware test · …>
```

## 10. Clean up

- Remove worktrees under `.maintenance/wt/` (`git worktree remove`), and delete merged local branches
  (`git branch -d`).
- Keep `.maintenance/` (the next run compares against `before.md` and the logs). It is git-ignored.
