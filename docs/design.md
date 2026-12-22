# Design decisions

Round 1 candidates and the user's choices, 2026-12-22. No ASUS, ROG or Aura logos are used anywhere.

**Chosen** (2026-12-22): the **led** icon family (column E of the icon sheet) for every plugin, category and action
icon, monochrome; key icons **do not show the lighting colour** (white only); control-bar **layout A "classic"**;
control-bar themes **mono** (the default), **rgb** (the current lighting colour) and **status**, selectable per
knob. Final icons: `design/final/` (below).

Every sheet folder in `docs/design/` holds `sheet.png` (rendered with headless Chrome from `sheet.html`, which
shows each icon at 144x144 with the 72x72 actions-list size below), `sheet.html`, `sheet.svg` and `labels.json`
(letter to source file).

## Icons

Round 1 (monochrome): `docs/design/icons-round-1/sheet.png`. Columns are the five style families, rows the
icons in this order: plugin, power on, power off, preset (colour), effect, release (hand back to Armoury Crate),
brightness (knob), hue (knob). The category icon (56x56) will reuse the plugin glyph of the chosen family. The
per-effect pictures for the `effect` key (static, breathing, colour cycle, rainbow) will be drawn in the chosen
family.

| Family | Letters (plugin, on, off, preset, effect, release, brightness, hue) | Description |
|---|---|---|
| outline | A, F, K, P, U, Z, AE, AJ | Open shapes, even 8 px strokes, round ends |
| filled | B, G, L, Q, V, AA, AF, AK | Solid silhouettes with cut-outs; off is a hollow bulb |
| badge | C, H, M, R, W, AB, AG, AL | The outline glyph, smaller, inside a rounded-square frame |
| linedot | D, I, N, S, X, AC, AH, AM | Thin 6 px geometric lines that end in dots (circuit-trace look) |
| led | E, J, O, T, Y, AD, AI, AN | An 11x11 dot matrix, like an LED panel |

Parts marked `class="accent"` take the second colour in stage B: the chip centre, the bulb rays (the bulb's
inside in `led`), the drop's centre, the sparkles, the arrowhead, the sun's rays and the selected hue segment.

Chosen: **led** (E, J, O, T, Y, AD, AI, AN). Four effect glyphs were added in the same family for the effect key
(static, breathing, colour cycle, rainbow; see `docs/images/icons.png`).

Round 1 (colour), on the provisional `outline` family: `docs/design/colour-round-1/sheet.png`. Accent `#3b82f6`,
second accent `#d946ef`, on the skill's tiles.

| Treatment | Letters (power on, preset, effect, brightness, hue) | Colours |
|---|---|---|
| mono | A, G, M, S, Y | white on black |
| flat | B, H, N, T, Z | accent lines on `#111418` |
| duotone | C, I, O, U, AA | white lines, accent parts in `#3b82f6` |
| gradient | D, J, P, V, AB | lines painted `#3b82f6` to `#d946ef` |
| pastel | E, K, Q, W, AC | pale tile, dark lines of the accent hue |
| neon | F, L, R, X, AD | glowing `#3b82f6` lines with `#d946ef` accent parts on black |
| off | AE (power off), AF, AG, AH (release), AI, AJ | dim grey `#5a5a5a` on `#111418` |

Live colour (icons that show the current lighting colour): `docs/design/live-colour-round-1/sheet.png`. Columns
are sample lighting colours: red `#ff3b3b`, orange `#ff9f1a`, green `#22e36b`, cyan `#22d3ee`, blue `#3b6bff`,
violet `#b44dff`.

| Row | Letters | Idea |
|---|---|---|
| preset, duotone | A-F | white drop, the centre dot in the current colour |
| power on, duotone | G-L | white bulb, the rays in the current colour |
| preset, flat | M-R | the whole glyph in the current colour |
| power on, neon | S-X | the whole glyph glowing in the current colour |
| power on, led family, duotone | Y-AD | white LED bulb, its inside lit in the current colour |

The renderer would lighten very dark colours (for example pure `#0000ff`) so the icon stays visible on black.

Chosen: **none of the colour treatments for keys**: the keys stay white on black and never show the lighting colour
(the live-colour ideas were shown and declined). A key whose action cannot be used is dimmed to grey.

## Control bar

Mockups (176x112, one sheet per layout): `docs/design/control-bar-round-1-a/sheet.png` to
`docs/design/control-bar-round-1-d/sheet.png`. In every sheet the rows are the states and the columns the themes
mono, rgb and status, so each row compares one state in mono and colour side by side.

| Row | Cells | State | Sample |
|---|---|---|---|
| 1 | A, B, C | on | brightness 80 %, static, violet |
| 2 | D, E, F | off | lights off (black while holding control) |
| 3 | G, H, I | effect running | 60 %, rainbow |
| 4 | J, K, L | pending | 85 % shown at once, marker until `Apply()` returns |
| 5 | M, N, O | released | Armoury Crate in control: `--`, "RELEASED" |
| 6 | P, Q, R | unavailable | LightingService stopped or control refused |
| 7 | S, T, U | not configured | "SET UP" |

| Layout | Description |
|---|---|
| A "classic" | label top left, colour swatch top right, value large, effect caption right, brightness bar along the bottom |
| B "strip" | a vertical strip on the left in the current colour, label, value, caption, brightness bar |
| C "ring" | a 270-degree brightness gauge on the left with the colour swatch inside; label, value and caption stacked right |
| D "meter" | a tall tile on the left that fills from the bottom in the current colour; label, value, caption, and the colour code while a colour is set |

| Theme | Idea |
|---|---|
| mono | white on black, like Stream Dock's built-in knobs (the skill's default). It cannot show the colour itself; only layout D shows the code. |
| rgb | the value, bar and swatch in the current lighting colour (sample violet `#b44dff`); warnings amber `#f5a623`, errors red `#ef4444`, released grey |
| status | a white interface; only the swatch shows the real colour; released teal `#2dd4bf`, pending blue `#60a5fa`, warnings amber, errors red |

Chosen layout: **A "classic"**. Default theme: **mono**, with the colour themes **rgb** and **status** offered
through each knob's `theme` setting. The plugin draws layout A with Pillow (`src/asus_aura/adapters/render/
pictures.py`) for the brightness knob (value %, level bar), the colour knob (hue on a spectrum bar with a marker)
and the effect knob (the effect name, one dot per effect); every state in the three themes is in
`docs/images/knob-states.png`.

| State | mono | rgb | status |
|---|---|---|---|
| on | white | value, bar and swatch in the lighting colour (lightened when too dark to read) | white, swatch in the colour |
| rainbow | white | spectrum bar and swatch | spectrum bar and swatch |
| pending | white dot | dot in the lighting colour | `#60a5fa` dot |
| released | white caption, value `--` grey | `#9ca3af` caption | `#2dd4bf` caption |
| unavailable, error | white, crossed swatch | `#ef4444` | `#ef4444` |
| set up | white | `#f5a623` | `#f5a623` |

## Final icons

`design/final/` holds the chosen icons as SVG sources, named after the images they become: `plugin.svg`,
`category.svg`, `icon-<action>.svg` (the 72x72 action icons) and `key-<glyph>.svg` (the key faces' glyphs). They
are written by `scripts/make_images.py` from the same dot grids the plugin draws (`adapters/render/icons.py`), and
the PNGs in the plugin folder are drawn with Pillow from those grids: a dot matrix needs no SVG renderer, so the
skill's optional resvg renderer was not installed.

## Regenerating

- Device images and design sources: `uv run python scripts/make_images.py`; documentation pictures:
  `uv run python scripts/screenshots.py` (CI checks both are committed up to date).

Run from the repository root, with `SKILL` set to the skill folder
(`plugin/skills/building-streamdock-integrations` of MiraBox-StreamDock-Plugin-Skills).

- Source SVGs: `design/icons/<action>/<family>[-<state>].svg`; colour treatments: `design/colour/`;
  control-bar layouts and states: `design/control-bar-{a,b,c,d}.svg`, `design/states.json`; mockups:
  `design/knob/mockups/`.
- Lint: `node $SKILL/scripts/svg-tools.mjs check design/icons`
- Treatments, for example: `node $SKILL/scripts/svg-tools.mjs treat design/icons/power/outline-on.svg --treatment all
  --accent "#3b82f6" --accent2 "#d946ef" --out design/colour/power`
- Mockups: `node $SKILL/scripts/svg-tools.mjs mockup design/control-bar-a.svg --states design/states.json --out design/knob/mockups`
  (once per layout)
- Sheets: `node $SKILL/scripts/svg-tools.mjs sheet --size key --columns 5 --title "Icons round 1" --out docs/design/icons-round-1 <files in row order>`
  (the file order is the one in `labels.json`); for the control bar `--size knob --columns 3` with
  `design/knob/mockups/control-bar-<layout>-*`.
- PNG: the optional resvg renderer is not installed, so `sheet.png` was rendered from `sheet.html` with headless
  Chrome on Windows (`chrome.exe --headless=new --screenshot=... --window-size=...`).
