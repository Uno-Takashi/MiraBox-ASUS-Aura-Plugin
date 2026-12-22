## What and why

## Checks

- [ ] `uv run pytest -q`
- [ ] `uv run ruff check .` and `uv run ruff format --check .`
- [ ] Pictures regenerated (`scripts/make_images.py`, `scripts/screenshots.py`) if the drawing changed
- [ ] `CHANGELOG.md` updated for user-visible changes
- [ ] No Aura SDK calls beyond the ones AGENTS.md allows (the domain's write gate refuses the rest), or the new ones have a source in ASUS's documentation, simulator support and tests
- [ ] The real lighting was not driven without the user present (tests use the simulated Aura SDK and fakes)
