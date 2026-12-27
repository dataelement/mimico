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

# A wider, layered setting for the interactive "now" view. The wings and
# character remain separate from the environment so they can react to activity.
save(
    "wing.svg",
    25,
    26,
    render(
        {
            (i, j): palette[c]
            for j, row in enumerate(wing.strip().splitlines())
            for i, c in enumerate(row)
            if c != "."
        }
    ),
    scale=4,
)
resting = dict(face)
for (px, py), color in face.items():
    if 12 <= py <= 20 and 10 <= px <= 25 and color in ("d8ff4e", "a3f62d", "243022"):
        resting[px, py] = "130e20"
rect(resting, 13, 18, 4, 1, "c4ff36")
rect(resting, 20, 18, 4, 1, "c4ff36")
save("rest.svg", 32, 32, render(resting), scale=4)
W, H = 640, 234
skydefs = (
    sky
    + """<linearGradient id="dusk" x2="0" y2="1">
<stop stop-color="#0c0a1b"/><stop offset=".26" stop-color="#201340"/><stop offset=".52" stop-color="#52318a"/><stop offset=".7" stop-color="#c770bf"/><stop offset=".77" stop-color="#feaaa5"/><stop offset="1" stop-color="#270d46"/></linearGradient>
<linearGradient id="bay" x2="0" y2="1">
<stop stop-color="#e286c1"/><stop offset=".4" stop-color="#825bbe"/><stop offset="1" stop-color="#24184b"/></linearGradient>"""
)
skydefs += halo("moon", "fff5cd") + halo("haze", "ffaece") + halo("blue", "7785ff")
world = '<rect width="640" height="234" fill="url(#dusk)"/>'
world += glow(545, 50, 107, 90, "blue", 0.42) + glow(455, 166, 218, 42, "haze", 0.82)
stars = {}
for _ in range(475):
    x, y = rand(0, 639), rand(0, 137)
    stars[x, y] = pick(
        ("774eae", "916db1", "553879", "4f397e", "92659b", "655883", "ceb6fb")
    )
for i in range(32):
    x, y = rand(0, 639), rand(13, 135)
    r = rand(1, 2)
    rect(stars, x - r, y, r * 2 + 1, 1, "ab80de")
    rect(stars, x, y - r, 1, r * 2 + 1, "cda7ed")
    stars[x, y] = "fffde5"
    world += glow(x, y, r * 5, r * 5, "dust", 0.47)
world += render(stars)
# Narrow glowing crescent on the far horizon.
moon = {}
for x in range(-17, 18):
    for y in range(-17, 18):
        if x * x + y * y < 17**2 and (x - 6) ** 2 + (y + 6) ** 2 > 15.7**2:
            moon[x + 547, y + 58] = "fff5ce" if x * x + y * y < 16**2 else "ffe3cf"
world += glow(547, 58, 44, 44, "moon", 0.35) + render(moon)
for x, y, w in [
    (100, 114, 125),
    (305, 125, 66),
    (361, 77, 51),
    (501, 106, 80),
    (555, 95, 132),
    (138, 133, 95),
    (239, 153, 131),
    (474, 135, 83),
    (303, 100, 44),
]:
    cloud = {}
    for k in range(7):
        x0 = x + rand(0, w * 3 // 4)
        ht = rand(2, 8)
        for dy in range(ht):
            rect(
                cloud,
                x0 + rand(-4, 2) + dy,
                y - dy - 1,
                rand(w // 7, w // 3),
                1,
                "965bba",
            )
    rect(cloud, x, y, w, 1, "d57acd")
    for j in range(9):
        rect(
            cloud,
            x + rand(-12, w),
            y + rand(1, 5),
            rand(2, w // 3),
            1,
            pick(("c179cc", "ba7aba", "d799d0")),
        )
    world += '<g opacity=".38">' + render(cloud) + "</g>"


def ridge(level, scale, phase, tone, accent):
    grid = {}
    noise = 0
    contour = []
    for x in range(W):
        noise = max(-3, min(3, noise + pick((-1, 0, 0, 1))))
        y = (
            int(
                level
                + scale
                * (
                    sin(x / 27 + phase)
                    + 0.53 * sin(x / 11.5 + phase)
                    + 0.23 * sin(x / 4.8 + phase)
                )
            )
            + noise
        )
        contour.append(f"H{x}V{y}")
        if rand(0, 5) < 2:
            rect(grid, x, y, 1, rand(1, 4), accent)
    return f'<path fill="#{tone}" d="M0 234{"".join(contour)}H640V234Z"/>' + render(
        grid
    )


world += ridge(156, 10, 0, "9960b5", "b06ab6") + ridge(169, 11, 8, "714595", "794e99")
world += glow(435, 180, 210, 32, "haze", 0.79)
world += ridge(178, 6, 3, "503679", "573779")
world += '<rect y="185" width="640" height="49" fill="url(#bay)"/>'
lake = {}
for i in range(580):
    y = rand(185, 233)
    rect(
        lake,
        rand(0, 639),
        y,
        rand(1, 12),
        1,
        pick(
            ("7755a7", "9e67bb", "b473ba", "a076cc", "f091c9")
            if y < 199
            else ("613b95", "8d62bd", "714984", "8850a2")
        ),
    )
world += render(lake)
for x, y, width in [
    (372, 122, 29),
    (337, 152, 18),
    (560, 142, 24),
    (304, 113, 10),
    (298, 148, 22),
    (581, 118, 10),
    (90, 69, 29),
]:
    world += '<g opacity=".75">' + island(x, y, width, width * 2 // 3) + "</g>"
    world += glow(x + width // 2, y + 3, width * 1.4, width, "fog", 0.32)


# Forest silhouettes in several sizes.
def fir(grid, x, y, height, colour, lit):
    rect(grid, x, y - height, 1, height, colour)
    for j in range(1, height - 3):
        radius = int(max(0, 0.17 * j + (j % 6 - 2) * 0.45))
        rect(grid, x - radius, y - height + j, 2 * radius + 1, 1, colour)
        if rand(0, 2) == 0:
            grid[x - radius, y - height + j] = lit


def bank(start, end, base, slope, dark, light, trees):
    layer = {}
    for x in range(start, end):
        y = int(
            base + (x - start) * slope + sin(x / 19) * 5 + sin(x / 5) * 2 + rand(-2, 2)
        )
        rect(layer, x, y, 1, max(0, H - y), dark)
        if rand(0, 5) == 0:
            fir(layer, x, y + 4, rand(trees // 3, trees), dark, light)
    return render(layer)


world += bank(0, 329, 169, 0.17, "2b1c54", "493173", 27)
world += bank(527, 640, 210, -0.42, "342257", "604383", 34)
world += bank(0, 242, 165, 0.31, "1d1036", "352054", 32)
world += bank(550, 640, 232, -0.54, "211739", "462867", 27)
world += glow(449, 164, 106, 41, "fog", 0.45)
# The character's garden. Lit grass, two waterfalls and dangling vines.
world += island(389, 162, 146, 83, True)
ground = {}
for x in range(390, 534):
    distance = abs(x - 460)
    ht = rand(1, 4) + int((1 - distance / 76) * 4)
    for j in range(ht):
        ground[x, 159 - j] = pick(("61804c", "589552", "78b954", "50aa6d", "509c70"))
    if rand(0, 2):
        ground[x, 159 - ht] = pick(("8bcb63", "b7fa58", "a3ee67"))
    if rand(0, 5) == 0:
        y = 168
        for j in range(rand(4, 36)):
            if rand(0, 4) == 1:
                x += pick((-1, 1))
            ground[x, y + j] = pick(("18635b", "205451", "376341", "66953f"))
            if rand(0, 3) == 1:
                rect(ground, x - 1, y + j, 2, 2, pick(("2c885f", "589944", "226657")))
for x in (394, 406, 434, 428, 451, 471, 482, 490, 501, 523, 529):
    y = rand(148, 153)
    rect(ground, x, y, 1, 157 - y, "b7e356")
    rect(ground, x - 1, y - 1, 3, 3, pick(("ffd991", "ff9ac8", "ffc1f4", "e38cff")))
    ground[x, y] = "fffbea"
    world += glow(x, y, 8, 8, "rose", 0.8)
world += render(ground)
for x, w in [(409, 13), (518, 6)]:
    world += glow(x + 4, 186, 19, 41, "blue", 0.8)
    world += f'<rect x="{x}" y="159" width="{w}" height="75" fill="url(#falls)"/>'
    splashes = {}
    for _ in range(w * 6):
        rect(
            splashes,
            x + rand(-1, w),
            rand(159, 230),
            1,
            rand(1, 7),
            pick(("8b7af8", "d898ef", "fbbefe", "ca87ff", "72aafa")),
        )
    rect(splashes, x, 159, w, 2, "e6eaff")
    world += render(splashes)
world += bank(0, 134, 190, 0.44, "110e24", "25193a", 42) + bank(
    572, 640, 236, -0.73, "130e27", "291847", 49
)
for x, y in [
    (350, 132),
    (379, 87),
    (409, 142),
    (421, 129),
    (521, 130),
    (508, 89),
    (560, 120),
    (369, 185),
    (501, 156),
    (503, 146),
    (533, 101),
    (400, 140),
]:
    world += (
        glow(x, y, 6, 6, "lime", 0.8)
        + f'<rect x="{x}" y="{y}" width="1.5" height="1.5" fill="#e3ff8c"/>'
    )
world += glow(461, 153, 52, 13, "lime", 0.42)
save("valley.svg", W, H, world, skydefs, 2)
