"""Mimico's sprites and tiny landscape. Regenerate with python scripts/draw_art.py."""

from collections import defaultdict
from math import sin
from pathlib import Path
from random import Random

out = Path(__file__).resolve().parents[1] / "web" / "art"
out.mkdir(exist_ok=True)
rng = Random(842)
pick, rand = rng.choice, rng.randint


def save(name, w, h, body, defs="", scale=1):
    (out / name).write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" overflow="hidden" width="{int(w * scale)}" height="{int(h * scale)}" '
        f'viewBox="0 0 {w} {h}" shape-rendering="crispEdges">\n<defs>{defs}</defs>\n{body}\n</svg>\n'
    )


def render(grid):
    """Encode equal-colour pixels as a group of horizontal runs."""
    regions = defaultdict(list)
    rows = defaultdict(dict)
    for (x, y), color in grid.items():
        rows[y][x] = color
    for y, row in rows.items():
        for x in sorted(row):
            color = row[x]
            if row.get(x - 1) == color:
                continue
            w = 1
            while row.get(x + w) == color:
                w += 1
            regions[color].append(f"M{x} {y}h{w}v1H{x}Z")
    return "".join(
        f'<path fill="#{c}" d="{"".join(d)}"/>\n' for c, d in regions.items()
    )


def rect(grid, x, y, w, h, color):
    for i in range(w):
        for j in range(h):
            grid[x + i, y + j] = color


def sprite(grid, x, y, rows, palette, flip=False):
    for j, line in enumerate(rows.strip().splitlines()):
        for i, code in enumerate(line.strip()):
            if code != ".":
                grid[x - i if flip else x + i, y + j] = palette[code]


# Thick, stepped terminals and oversize lime dots.
glyphs = {
    "m": """
..####..####..
..####..####..
##############
##############
####..####..####
####..####..####
####..####..####
####..####..####
####..####..####
####..####..####""",
    "i": """
####
####
####
####
####
####
####
####
####
####""",
    "c": """
..########
..########
############
####........
####
####
####........
############
..########
..########""",
    "o": """
..########
..########
############
############
####....####
####....####
############
############
..########
..########""",
}
letters = {}
for x, c in zip((0, 18, 24, 42, 48, 62), "mimico"):
    sprite(letters, x, 6, glyphs[c], {"#": "fff9ea"})
    if c == "i":
        rect(letters, x, 0, 4, 4, "c4ff36")
save("wordmark.svg", 74, 16, render(letters), scale=5)


# A sprout attached to the bean's forehead is a permanent identifying mark.
def bean(g, x, y):
    sprite(
        g,
        x,
        y,
        """
    ..................HHHHHH.
    ........GGG......HHHHHHH.
    ........GHHGG...GHHGGGGG.
    ........GGHHGG.GHGGGGG...
    .........GGGGGSGG........
    ...........GGGSG.........
    .............GS..........
    .............GS..........
    .........PPPPSPPPPP......
    .......PPppppppppppPP....
    .....PPppbbbbbbbbbbbpPP..
    ....PppbbbbbbbbbbbbbbbpP.
    ...PpbbbbbbbbbbbbbbbbbbpP
    ..PpbbbbbbaaaabbbaaaaabbP
    ..PpbbbbbaaHHHaaaaHHHabbP
    .PpbbbbbbaaHHHaaaaHHHabbP
    .PpbbbbbbaaHHHaaaaHHHabbP
    .PpbbbbbbaaGGGaaaaGGGabbP
    .PpbbbbbbaaGGGaaaaGGGabbP
    .PpbbbbbbbbaaaabbbaaabbpP
    .PpbbbbbbbbbbbbbbbbbbbpP.
    ..PpbbbbbbbbbbbbbbbbbpP..
    ..PpbbbbbbbbbbbbbbbbbP...
    ...PpbbbbbbbbbbbbbbbpP...
    ....PppbbbbbbbbbbbbpP....
    .....PpbbbbppppbbbbP.....
    .....PpbbbpPPPPpbbpP.....
    ......PpppP....PppP......
    .......PPP......PP.......
    """,
        dict(
            H="d8ff4e",
            G="a3f62d",
            S="75d532",
            P="e8a2ff",
            p="7547a4",
            b="130e20",
            a="243022",
        ),
    )


def glow(cx, cy, w, h, fill, opacity=1):
    return (
        f'<ellipse cx="{cx}" cy="{cy}" rx="{w}" ry="{h}" '
        f'fill="url(#{fill})" opacity="{opacity}"/>\n'
    )


def halo(name, color):
    return (
        f'<radialGradient id="{name}"><stop stop-color="#{color}" stop-opacity=".60"/>'
        f'<stop offset=".5" stop-color="#{color}" stop-opacity=".16"/>'
        f'<stop offset="1" stop-color="#{color}" stop-opacity="0"/></radialGradient>\n'
    )


def shine(x, y):
    return glow(x + 12, y + 16, 4, 6, "lime", 0.45) + glow(
        x + 19, y + 16, 4, 6, "lime", 0.45
    )


face = {}
bean(face, 3, 1)
save("avatar.svg", 32, 32, render(face) + shine(3, 1), halo("lime", "c8ff22"), 4)

sky = """<linearGradient id="sky" x2="0" y2="1">
  <stop stop-color="#0e071e"/><stop offset=".48" stop-color="#210828"/>
  <stop offset=".8" stop-color="#42105a"/><stop offset="1" stop-color="#922dab"/>
</linearGradient>
<linearGradient id="night"><stop stop-color="#0e0819" stop-opacity=".85"/>
  <stop offset=".28" stop-color="#10071c" stop-opacity=".85"/>
  <stop offset=".52" stop-color="#120919" stop-opacity=".55"/>
  <stop offset=".73" stop-color="#120919" stop-opacity="0"/>
</linearGradient>
<linearGradient id="falls" x2="0" y2="1">
  <stop stop-color="#f7caff"/><stop offset=".55" stop-color="#bd74ed"/>
  <stop offset="1" stop-color="#9230bb" stop-opacity=".15"/>
</linearGradient>
"""
for name, tint in [
    ("lime", "c4ff22"),
    ("rose", "ff6d97"),
    ("fog", "db77f9"),
    ("dust", "ffcefa"),
]:
    sky += halo(name, tint)

stage = '<rect width="440" height="98" fill="url(#sky)"/>\n'
stage += glow(316, 103, 152, 65, "fog", 0.47)
cosmos = {}
for _ in range(145):
    x, y = rand(0, 440), rand(0, 82)
    cosmos[x, y] = pick(
        ("512159", "4a1956", "7e4881", "713571", "683466", "955890", "f2aafe")
    )
for x, y in [
    (249, 24),
    (395, 19),
    (288, 55),
    (229, 43),
    (362, 11),
    (428, 8),
    (186, 19),
]:
    rect(cosmos, x - 1, y, 3, 1, "995a98")
    rect(cosmos, x, y - 1, 1, 3, "995a98")
    cosmos[x, y] = "ffd4ff"
    stage += glow(x, y, 7, 7, "dust", 0.3)
stage += render(cosmos)


def mountains(offset, y, variation, color):
    contour = []
    prev = 0
    for x in range(0, 440, 2):
        h = int(
            y
            + variation * (sin(x / 12 + offset) + 0.36 * sin(x / 4.2 + offset))
            + rand(-1, 1)
        )
        if h != prev:
            contour.append(f"H{x}V{h}")
            prev = h
    return f'<path fill="#{color}" d="M0 98{"".join(contour)}H440V98Z"/>\n'


stage += mountains(3, 72, 5, "55166a")
stage += mountains(2, 78, 7, "71258f")
stage += glow(292, 102, 165, 25, "fog", 1)
stage += mountains(1, 88, 8, "54146c")
stage += mountains(0.4, 94, 8, "320939")
stage += glow(294, 96, 66, 17, "fog", 0.59)


def island(x, y, width, depth, main=False):
    layer = {}
    cliffs = ("150c24", "210e35", "381244", "56206f", "742a8d", "ab48c9", "ea85f7")
    for dx in range(0, width, 2):
        thickness = int(depth * (1 - abs(2 * dx / width - 1) * 0.79))
        thickness += rand(-2, 1)
        shade = rand(0, 3)
        for dy in range(thickness):
            lit = (3 if dy < 3 else 0) + (2 if rand(0, 16) == 0 else 0)
            tone = min(6, max(0, shade + lit - int(3 * dy / depth)))
            rect(layer, x + dx, y + dy, 2, 1, cliffs[tone])
    leaves = (
        ("ccff5a", "a9db4c", "78b645", "576d39", "2b4130")
        if main
        else ("9953ab", "ad65b9", "783190", "692085", "451450")
    )
    for dx in range(width):
        rect(layer, x + dx, y - 1, 1, rand(1, 3), pick(leaves[:3]))
        rect(layer, x + dx, y - 2, 1, 1, pick(leaves[:2]))
        if rand(0, 4) == 0:
            height = rand(2, 5)
            rect(layer, x + dx, y - height, 1, height - 1, pick(leaves[:3]))
        if main and rand(0, 10) == 0:
            for dy in range(1, rand(5, 17)):
                rect(layer, x + dx + pick([0, 0, 1]), y + dy, 1, 1, pick(leaves[2:]))
    return render(layer)


stage += '<g opacity=".6">' + island(233, 70, 22, 14) + island(268, 82, 16, 11) + "</g>"
stage += '<g opacity=".57">' + island(342, 88, 20, 9) + island(259, 58, 7, 6) + "</g>"
stage += island(366, 59, 90, 37, True)
stage += glow(386, 77, 21, 36, "fog", 0.33)
stage += '<path fill="url(#falls)" d="M377 57h12v42h-8V81h-2V65h-2Z"/>'
water = {}
for i in range(56):
    x, y = rand(380, 388), rand(61, 97)
    rect(
        water,
        x,
        y,
        1,
        rand(1, 5),
        pick(("c476f3", "d483ff", "ba5add", "b45be0", "f99eff")),
    )
for i in range(24):
    rect(
        water, rand(377, 391), rand(58, 97), 1, 1, pick(("fbbcff", "e779ff", "b45be0"))
    )
stage += render(water)

plant = {}
sprite(
    plant,
    402,
    40,
    """
....rrr....
...rPPPr...
.rrPPPPPr..
rPPPWWWPPrr
rPPWWWWWPPr
rPPPWWWPPPr
.rrPPWPPrr.
...rrrrr...
.....S.....
.....S..GGG
.GG..S.GGGG
.GGGGSggg..
..gggSg....
....gS.....
....gS.....
....gS.....
....gS.....
""",
    dict(r="ff5d70", P="ff98a5", S="b8e75a", W="fffcdc", G="d4ff71", g="7aad40"),
)
stage += (
    glow(407, 45, 18, 18, "rose") + render(plant) + glow(407, 44, 6, 6, "dust", 0.8)
)

for x, y, k in [
    (215, 79, 1),
    (224, 75, 2),
    (237, 65, 1),
    (246, 63, 2),
    (257, 58, 1),
    (270, 57, 2),
    (276, 52, 2),
    (283, 48, 3),
    (292, 42, 2),
    (355, 48, 1),
    (362, 49, 2),
]:
    stage += glow(x, y, k * 4, k * 4, "lime", 0.55)
    stage += f'<rect x="{x}" y="{y}" width="{k}" height="{k}" fill="#b2fd38"/>'
wings = {}
wing = """
HHHHHHH..................
HHHHHHHHHHH..............
HHHHGGGGGGHHHH...........
HHHGGdddGGGGHHHH.........
HHHGddddddGGGGHHHH.......
GHHddMMMddddGGGGGHG......
.HHddMMMMMddddddGGHG.....
.HHGdddMMMMMMddddGGHG....
..HHGddddMMMMMMMMddGHG...
..HHHGGdddddMMMMMMMdGHG..
...GHHGGdddddddMMMMMdGGG.
....GHHHGGdddddddMMMMddG.
.....GGHHHGGGGdddddMMdddG
......GGGHHHHHGGGGGGGdddG
........GGHHHHHHHHHHHHGGG
............GGGGHHHHHGGGG
...........GGGdddddddddGG
..........GHHddMMMMMMMddG
.........GHGGddMMMMMMMdGG
........GHGGdMMMMMMMMddGG
........GHGddMMMMMMMddGG.
.......GHGddMMMMMdddGGG..
.......HHGddMMMMddGGGG...
.......HHHGGddddGGGG.....
.......GHHHHGGGGGG.......
........GGHHHHGG.........
"""
palette = dict(d="242044", G="76df47", H="c2ff30", M="8affa5")
sprite(wings, 0, 0, wing, palette)
big = {}
for py in range(38):
    for px in range(35):
        color = wings.get((px * 25 // 35, py * 26 // 38))
        if color:
            big[278 + px, 17 + py] = color
            big[353 - px, 11 + py] = color
wings = big
# Overlapping wings sit behind the bean. A scattering of pixels forms its trail.
for _ in range(45):
    x, y = rand(263, 294), rand(16, 55)
    if (x, y) not in wings:
        rect(wings, x, y, 1, 1, pick(("85db68", "5aaf4a", "aeff30")))
stage += glow(302, 40, 33, 35, "lime", 0.44) + glow(337, 26, 28, 30, "lime", 0.44)
stage += render(wings)
flyer = {}
bean(flyer, 307, 29)
stage += render(flyer) + shine(307, 29)
stage += '<rect width="440" height="98" fill="url(#night)"/>'
save("hero.svg", 440, 98, stage, sky, 2.5)
