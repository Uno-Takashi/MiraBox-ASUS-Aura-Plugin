"""The icons: the "led" family the user chose (an 11x11 dot matrix, like an LED panel), white only.

Each icon is a grid of dots: '#' a dot, '*' a dot that the design marks as accent (drawn the same here: the key
icons stay white, they never show the lighting colour), '.' nothing. The same grids make the design sources
(`design/final/*.svg`, written by scripts/make_images.py) and the PNGs, so the device shows what the design sheet
showed (docs/design/icons-round-1, column E).
"""

from __future__ import annotations

from PIL import Image, ImageDraw

GRID = 11
WHITE = (255, 255, 255, 255)

ICONS: dict[str, tuple[str, ...]] = {
    "plugin": (
        "...#.#.#...",
        ".#########.",
        ".#.......#.",
        "##.......##",
        ".#...*...#.",
        "##..***..##",
        ".#...*...#.",
        "##.......##",
        ".#.......#.",
        ".#########.",
        "...#.#.#...",
    ),
    "power-on": (
        ".....*.....",
        ".*.......*.",
        "...#####...",
        "..#*****#..",
        "*.#*****#.*",
        "..#*****#..",
        "...#***#...",
        "....#*#....",
        "....###....",
        "....###....",
        ".....#.....",
    ),
    "power-off": (
        "...........",
        "...........",
        "...#####...",
        "..#.....#..",
        "..#.....#..",
        "..#.....#..",
        "...#...#...",
        "....#.#....",
        "....###....",
        "....###....",
        ".....#.....",
    ),
    "preset": (
        ".....#.....",
        "....#.#....",
        "....#.#....",
        "...#...#...",
        "..#.....#..",
        "..#..*..#..",
        ".#..***..#.",
        ".#.*****.#.",
        ".#..***..#.",
        "..#.....#..",
        "...#####...",
    ),
    "effect": (
        "...........",
        "........*..",
        ".*......*..",
        "......*****",
        "........*..",
        "........*..",
        "...........",
        ".###.....##",
        "#...#...#..",
        ".....###...",
        "...........",
    ),
    "release": (
        "...........",
        "...*.......",
        "..**.......",
        ".*#######..",
        "..**.....#.",
        "...*......#",
        "..........#",
        "..........#",
        ".........#.",
        "...######..",
        "...........",
    ),
    "brightness": (
        ".....*.....",
        ".*.......*.",
        "...........",
        "....###....",
        "...#####...",
        "*..#####..*",
        "...#####...",
        "....###....",
        "...........",
        ".*.......*.",
        ".....*.....",
    ),
    "hue": (
        "....***....",
        "..#.....#..",
        ".#.......#.",
        ".#.......#.",
        "#.........#",
        "#....#....#",
        "#.........#",
        ".#.......#.",
        ".#.......#.",
        "..#.....#..",
        "....###....",
    ),
    "effect-static": (
        "...........",
        "...........",
        "....###....",
        "...#####...",
        "..#######..",
        "..#######..",
        "..#######..",
        "...#####...",
        "....###....",
        "...........",
        "...........",
    ),
    "effect-breathing": (
        "...........",
        ".....#.....",
        ".....#.....",
        ".....#.....",
        "...#.#.#...",
        "...#.#.#...",
        "...#.#.#...",
        ".#.#.#.#.#.",
        ".#.#.#.#.#.",
        ".#.#.#.#.#.",
        "...........",
    ),
    "effect-cycle": (
        "...........",
        "....####...",
        "...#....#..",
        "..#....###.",
        "..#.....#..",
        "...........",
        "..#.....#..",
        ".###....#..",
        "..#....#...",
        "...####....",
        "...........",
    ),
    "effect-rainbow": (
        "...........",
        "...........",
        "...*****...",
        "..*.....*..",
        ".*..###..*.",
        "*..#...#..*",
        "*.#..#..#.*",
        "*.#.#.#.#.*",
        "*.#.#.#.#.*",
        "*.#.#.#.#.*",
        "...........",
    ),
}

DOT = 0.42  # dot radius as a share of the grid step (the design's 4.2 px on a 10 px step)


def dots(name: str) -> list[tuple[int, int, bool]]:
    """(column, row, accent) of every dot of icon `name`."""
    return [(c, r, ch == "*") for r, row in enumerate(ICONS[name]) for c, ch in enumerate(row) if ch in "#*"]


def draw_icon(img: Image.Image, name: str, box: tuple[float, float, float, float], fill=WHITE) -> None:
    """Draw icon `name` into `box` (left, top, right, bottom) of `img`, square, centred."""
    left, top, right, bottom = box
    size = min(right - left, bottom - top)
    step = size / GRID
    x0 = left + (right - left - size) / 2
    y0 = top + (bottom - top - size) / 2
    r = step * DOT
    d = ImageDraw.Draw(img)
    for c, row, _ in dots(name):
        cx, cy = x0 + (c + 0.5) * step, y0 + (row + 0.5) * step
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill)


def icon(name: str, size: int, background=(0, 0, 0, 0), margin: float = 0.08, scale: int = 4) -> Image.Image:
    """Icon `name` alone, `size` x `size` pixels, drawn at `scale` times and scaled down for smooth dots."""
    big = Image.new("RGBA", (size * scale, size * scale), background)
    m = size * scale * margin
    draw_icon(big, name, (m, m, size * scale - m, size * scale - m))
    return big.resize((size, size), Image.LANCZOS)


def svg(name: str) -> str:
    """The design source of icon `name`: the same grid on a 144 x 144 canvas, as the round-1 sheet drew it."""
    main = "".join(f'<circle cx="{22 + c * 10}" cy="{22 + r * 10}" r="4.2"/>' for c, r, a in dots(name) if not a)
    accent = "".join(f'<circle cx="{22 + c * 10}" cy="{22 + r * 10}" r="4.2"/>' for c, r, a in dots(name) if a)
    body = f'<g fill="currentColor">{main}</g>'
    if accent:
        body += f'\n<g class="accent" fill="currentColor">{accent}</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 144 144" width="144" height="144">\n{body}\n</svg>\n'
