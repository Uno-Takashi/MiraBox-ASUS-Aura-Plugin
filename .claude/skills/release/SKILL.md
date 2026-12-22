---
name: release
description: Publish a new version of the plugin, the command line and the library as a GitHub release. Picks the version (Semantic Versioning), bumps it in pyproject.toml, manifest.json and _version.py, writes the CHANGELOG section, merges the release pull request once CI is green, pushes the vX.Y.Z tag, watches the release workflow build and smoke-test the Windows binaries, and checks the published files, checksums and build provenance. Asks before anything public happens. Use when asked to "release", "publish a version", "cut vX.Y.Z", "tag a release", or when maintenance decides to publish a patch release.
---

# release — publish vX.Y.Z

Read [AGENTS.md](../../../AGENTS.md) first; its rules (lighting safety, the allowed Aura SDK calls, English, tests,
versions) apply here.

- A release is public and cannot be fully taken back (people download it, the tag is cached). **Ask** where this
  file says **ask** (`AskUserQuestion`; when running as a subagent, stop there and return the question as
  "waiting for the user"). Decide everything else yourself.
- Never push to `main` directly; the version bump goes through a pull request. Merge only when every CI check is
  green (`gh pr merge --merge`), never with a red or pending check.
- Never move or delete a tag that has been pushed, and never edit a published release's files. A broken release
  is fixed by the next patch version (§7).
- Windows only: the plugin and the command line drive ASUS's Aura SDK, which exists only on Windows. A release has
  no macOS plugin binary and no macOS or Linux command line.
- `<V>` is the new version without the `v` (`0.2.0`), `<T>` the tag (`v0.2.0`), `<P>` the previous tag
  (`git describe --tags --abbrev=0`, none before the first release).

## 1. Prepare

1. On `main`, clean and up to date: `git status` clean (if not, **ask**; do not touch it), `git fetch origin --tags`,
   `git switch main && git pull --ff-only`, `uv sync --frozen`.
2. Nothing half-done: `gh pr list` (open PRs meant for this release should be merged first; **ask** if unsure) and
   the last CI run on `main` is green (`gh run list --branch main --workflow CI --limit 1`).
3. See what changed since `<P>`: `git log --oneline <P>..HEAD` and the `## [Unreleased]` section of `CHANGELOG.md`.
   If nothing user-visible changed (only CI, docs for developers, tests), say so and stop: no release needed.

## 2. Choose the version

Semantic Versioning, read for this project (still `0.x`, so a breaking change bumps the minor):

| Change since `<P>` | Bump |
|---|---|
| Fixes only: bugs, security fixes, dependency updates shipped in the binaries (comtypes, Pillow, websocket-client, PyInstaller, the Python patch version) | patch `0.1.0 -> 0.1.1` |
| New actions, effects, settings, device types, CLI commands or library functions; behaviour changes users notice | minor `0.1.1 -> 0.2.0` |
| Breaking: removed or renamed action UUIDs or settings (keys lose their configuration), CLI commands, flags or output, library API | minor while `0.x` (major from `1.0.0`) |

Never change an action UUID in `manifest.json` (MiraBox Stream Dock would drop the users' keys) without saying so as a
breaking change. **Ask** "Release <T> (<patch/minor>: <one-line summary>)?" and wait for the answer.

## 3. The release pull request (`release/<T>`)

If the version files already say `<V>` and `CHANGELOG.md` already has its section (the first release, or a PR that
prepared it), skip to step 5 with that PR merged.

1. `git switch -c release/<T>` from the fresh `main`.
2. Bump `<V>` in all three places; the tests check they agree and the release build checks them against the tag
   (`scripts/package.py --check-tag`):
   - `pyproject.toml` `[project] version`
   - `com.unotakashi.asusaura.sdPlugin/manifest.json` `"Version"`
   - `src/asus_aura/_version.py` `VERSION`
3. `uv lock` (the lock file records the project's own version).
4. `CHANGELOG.md` (Keep a Changelog): move the `## [Unreleased]` entries into a new `## [<V>] - <today, YYYY-MM-DD>`
   section below an empty `## [Unreleased]`, grouped as `Added` / `Changed` / `Fixed` / `Security` / `Removed`, in
   words a user understands. Update the links at the bottom:
   `[Unreleased]: .../compare/<T>...HEAD` and add `[<V>]: .../compare/<P>...<T>`. The release notes are this section
   (the release workflow copies it), so it must not be empty.
5. If the README's support table (tested motherboards and Aura devices, Armoury Crate and Aura SDK versions) or the
   requirements changed with this release, check they are true now.
6. Checks: `uv run pytest -q` (coverage at least 95 %) and `uv run ruff check . && uv run ruff format --check .`.
7. Commit `chore(release): <T>`, push, open the PR (fill in `.github/pull_request_template.md`; list the user-visible
   changes). Wait for CI: the Windows build (tests, both binaries, their smoke tests, the licence texts, the zips)
   must pass, since the release builds the same way. Then merge with `gh pr merge --merge` and
   `git switch main && git pull --ff-only`.

## 4. Hardware check (ask, optional)

Only if a user is at the Windows PC with the Aura lighting and the release changes how the lighting is driven
(colours, effects, brightness, taking or handing back control): **ask** "Try the build on your Stream Dock and Aura
lighting before tagging?". Build on Windows (docs/development.md, "Building"; from WSL with the Windows `uv.exe`),
install only with the user's agreement (quit Stream Dock first), set colours or effects only as the user asks, and
hand control back to Armoury Crate afterwards (the Release key or the command line's `release`), checking with the
user that the Armoury Crate profile returned. Skip otherwise and say so in the report.

## 5. Tag and push (ask)

**Ask** "Push the tag <T> and publish the release?" (unless the user already said so for this version). Then, on
`main` at the merge commit of step 3:

```bash
git tag -a <T> -m "<T>"
git push origin <T>
```

This starts `.github/workflows/release.yml`: it runs `test.yml` (lint, tests, images) and calls `build.yml` with
the tag (on Windows: the tests, builds and smoke-tests the plugin and the command line, writes the licence texts,
checks the tag against the versions; then assembles the plugin zip and `SHA256SUMS.txt`), then attests build
provenance and publishes the release with the CHANGELOG section as notes. If anything fails, nothing is published.

Watch the run until it ends (`gh run watch <id> --exit-status`, run in the background; get the id from
`gh run list --workflow Release --limit 1`). It takes about as long as the Windows build in CI.

## 6. Check the release

1. `gh release view <T> --json name,isDraft,isPrerelease,assets` lists exactly:
   - `com.unotakashi.asusaura.sdPlugin.zip`
   - `asus-aura-<V>-windows-x86_64.zip`
   - `SHA256SUMS.txt`

   (The full licence texts travel inside both zips only, like the sibling plugins.)
2. Download into a new empty directory and check: `gh release download <T> --dir <empty dir>`, then
   `sha256sum -c SHA256SUMS.txt` there, and `gh attestation verify <file> --repo <owner>/<repo>` for both zips.
3. Look inside the plugin zip (Python `zipfile`, `unzip` may be missing): `manifest.json` says `"Version": "<V>"`,
   `AsusAura.exe` is there (and no macOS binary), and `LICENSE`, `THIRD_PARTY_NOTICES.md` and
   `THIRD_PARTY_LICENSES.txt` (its first line says "binaries for windows-x86_64" and `<V>`) are there. The command
   line zip has `asus-aura.exe`, `README.txt` and the same three licence files.
4. The release page shows the CHANGELOG section and the file table; the README's Release and Downloads badges
   pick up the new version.

## 7. If something went wrong

- **The release workflow failed before publishing** (a test, the build, a smoke test, the licence step, the tag
  check, the notes): no release exists. Fix the cause in a PR. If the fix changes code, use the next patch version
  (new tag); do not move the pushed tag. If only the workflow failed for a transient reason (runner, network),
  re-run it: `gh run rerun <id> --failed`.
- **A published release is broken**: do not delete or replace files. **Ask** whether to mark it as a pre-release
  or edit its notes with a warning (`gh release edit <T> --prerelease` / `--notes-file`), then fix and release the
  next patch version.

## 8. Report

```markdown
## release <T>
- Version: <P> -> <T> (<patch/minor>), PR #<n>
- Release: <url> (<number> files, checksums OK, provenance verified)
- Hardware check: <what was tried / SKIP>
- Notes: <anything the user should know: untested devices, follow-ups>
```

Then clean up: delete the merged `release/<T>` branch locally (`git branch -d release/<T>`); GitHub keeps the
remote one unless the repository deletes merged branches.
