"""Draw the four Mimico app thumbnails with Python's standard library."""

from collections import defaultdict
from math import isqrt
from pathlib import Path
from random import Random
from xml.etree import ElementTree

OUT = Path(__file__).resolve().parents[1] / "web" / "art"
W, H = 160, 80
rng = Random()
rand = rng.randint
pick = rng.choice


def begin(name, colors):
    rng.seed(name)
    art.clear()
    stops = "".join(
        f'<stop offset="{i / (len(colors) - 1):.3f}" stop-color="#{c}"/>'
        for i, c in enumerate(colors)
    )
    art.append(
        f'<defs><linearGradient id="sky" x2="0" y2="1">{stops}</linearGradient></defs>'
    )
    art.append('<rect width="160" height="80" fill="url(#sky)"/>')


def flush():
    # Each opaque layer is reduced to non-overlapping horizontal runs.
    paths = defaultdict(list)
    for y in range(H):
        x = 0
        while x < W:
            color = pixels.get((x, y))
            left = x
            while x < W and color == pixels.get((x, y)):
                x += 1
            if color:
                paths[color].append(f"M{left} {y}H{x}v1H{left}Z")
    art.extend(
        f'<path fill="#{col}" d="{"".join(parts)}"/>' for col, parts in paths.items()
    )
    pixels.clear()


def save(name):
    flush()
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="480" height="240" '
        'viewBox="0 0 160 80" shape-rendering="crispEdges">\n'
        + "\n".join(art)
        + "\n</svg>\n"
    )
    ElementTree.fromstring(svg)
    (OUT / f"{name}.svg").write_text(svg)


def glow(x, y, radius, color):
    flush()
    gid = f"light{len(art)}"
    art.append(
        f'<defs><radialGradient id="{gid}"><stop stop-color="#{color}" stop-opacity=".8"/>'
        f'<stop offset="1" stop-color="#{color}" stop-opacity="0"/></radialGradient></defs>'
        f'<circle cx="{x}" cy="{y}" r="{radius}" fill="url(#{gid})"/>'
    )


def rect(x, y, w, h, color):
    for i in range(x, x + w):
        for j in range(y, y + h):
            pixels[i, j] = color


def disk(x, y, r, color):
    for j in range(-r, r + 1):
        half = isqrt(r * r - j * j)
        rect(x - half, y + j, 1 + 2 * half, 1, color)


def points(nodes):
    for (x, y), (u, v) in zip(nodes, nodes[1:]):
        n = max(abs(x - u), abs(y - v))
        for t in range(n):
            yield round(x + (u - x) * t / n), round(y + (v - y) * t / n)
    yield nodes[-1]


def ridge(nodes, color):
    for x, y in points(nodes):
        rect(x, y, 1, H - y, color)


def stars(k, colors):
    for _ in range(k):
        x, y = rand(0, W - 1), rand(2, 52)
        color = pick(colors)
        if rand(0, 13) == 0:
            rect(x - 1, y, 3, 1, color)
            rect(x, y - 2, 1, 5, color)
        else:
            pixels[x, y] = color


def pine(x, y, h, color):
    rect(x - 1, y - h, 2, h, color)
    for j in range(h - 3):
        width = j // 4 + j % 5 // 2
        rect(x - width, y - h + j, 2 * width + 1, 1, color)


def solar():
    begin("solar", ["943867", "ff7957", "ffd677", "e26563"])
    glow(49, 29, 41, "fff37c")
    disk(49, 29, 17, "fff3ac")
    for x, y, w in [
        (12, 18, 17),
        (23, 20, 22),
        (55, 26, 30),
        (3, 28, 35),
        (73, 12, 22),
        (84, 10, 18),
        (119, 16, 34),
    ]:
        rect(x, y, w, 1, "ffd592")
    ridge(
        [
            (0, 29),
            (14, 23),
            (35, 39),
            (49, 34),
            (57, 39),
            (74, 28),
            (90, 34),
            (112, 17),
            (143, 39),
            (160, 31),
        ],
        "db6365",
    )
    ridge(
        [
            (0, 35),
            (24, 43),
            (39, 41),
            (55, 49),
            (74, 38),
            (93, 47),
            (136, 22),
            (160, 38),
        ],
        "933858",
    )
    for i in range(33):
        x = rand(0, 162)
        pine(x, 60, rand(9, 17) + abs(77 - x) // 5, "532144")
    for x in (6, 13, 139, 151, 160):
        pine(x, 65, rand(26, 42), "291735")
    ridge([(0, 47), (26, 55), (75, 58), (105, 54), (160, 50)], "241535")
    # Cottage, tiled roof, sunlit gable and lit window.
    rect(85, 36, 45, 21, "70304a")
    rect(85, 36, 23, 21, "ff9961")
    rect(117, 20, 6, 11, "582443")
    rect(116, 19, 8, 2, "3b1938")
    for i in range(18):
        rect(96 - i, 21 + i, 41 + 2 * i, 1, "301934")
        if i > 3:
            rect(96 - i + 4, 21 + i, 2 * i - 7, 1, "ffae61")
        if i % 4 == 0:
            rect(97 + i, 21 + i, 34, 1, "613155")
    rect(110, 40, 20, 16, "4a1e3f")
    rect(92, 44, 9, 13, "692b47")
    for x in [95, 114, 122]:
        rect(x, 43 if x > 100 else 34, 4, 6, "ffdf76")
    glow(120, 46, 12, "ff9940")
    for _ in range(60):
        rect(
            rand(0, 159),
            rand(57, 77),
            rand(1, 5),
            1,
            pick(["613459", "412045", "7c3a59"]),
        )
    # Tilted photovoltaic array in the foreground.
    for x in [25, 67]:
        rect(x, 62, 4, 12, "0c1534")
        rect(x + 1, 64, 1, 9, "78689c")
    for i in range(26):
        x = 25 - i // 2
        rect(x - 1, 41 + i, 64, 2, "121437")
        rect(x, 41 + i, 62, 1, "94b5ef")
        for col in range(5):
            if i % 8 and i < 25:
                rect(x + 1 + 12 * col, 41 + i, 11, 1, "3951a2" if col < 2 else "243578")
                rect(x + 3 + 12 * col, 41 + i, 1, 1, "687dd1")
    rect(25, 41, 62, 1, "fff1c7")
    save("solar")


def portfolio():
    begin("portfolio", ["031b2b", "073346", "067369", "0eb07c"])
    stars(80, ["6dbabe", "398191", "297580"])
    glow(114, 36, 52, "0dc790")
    for floor, base, window in [
        (40, "09505c", "439592"),
        (50, "0c334a", "258d91"),
        (59, "08152d", "27bba1"),
    ]:
        x = -2
        while x < W:
            w, y = rand(5, 15), rand(floor - 13, floor + 15)
            rect(x, y, w, H - y, base)
            if rand(0, 1):
                rect(x + 2, y - 4, w - 4, 4, base)
                rect(x + w // 2, y - 9, 1, 10, base)
            for j in range(y + 2, H, 4):
                for i in range(x + 2, x + w - 1, 3):
                    if rand(0, 3) == 0:
                        rect(i, j, 1, 2, window)
            x += w + 1
    # Candles give the curve context at larger sizes.
    prices = [
        (0, 53),
        (17, 45),
        (23, 49),
        (37, 31),
        (54, 42),
        (69, 27),
        (79, 34),
        (91, 31),
        (98, 38),
        (118, 17),
        (128, 23),
        (146, 9),
    ]
    for x, y in points(prices):
        if x % 6 == 0:
            h = rand(4, 10)
            c = pick(["429a91", "278e86", "216582"])
            rect(x, y + 6, 1, h + 9, c)
            rect(x - 1, y + 9, 3, h, c)
    for x, y in points(prices):
        rect(x - 1, y - 2, 4, 6, "119d76")
    glow(146, 9, 15, "cdff67")
    for x, y in points(prices):
        rect(x, y - 1, 2, 3, "caff6a")
    for x, y in prices[3::4]:
        disk(x, y, 2, "f1ffcb")
    disk(146, 9, 4, "caff6a")
    disk(146, 9, 2, "f8ffdd")
    save("portfolio")


def media():
    begin("media", ["1b0b3d", "55228a", "aa53bb", "f087ca"])
    stars(110, ["a574e3", "e1c7ff", "916bde"])
    glow(76, 37, 62, "ee66ff")
    for x, y, w in [(2, 38, 18), (133, 31, 11), (6, 46, 36), (115, 41, 41)]:
        rect(x, y, w, 2, "b17de3")
        rect(x + 4, y - 2, w // 2, 2, "b17de3")
    ridge([(0, 55), (30, 62), (52, 53), (93, 66), (145, 49), (160, 56)], "5d309b")
    rect(0, 63, W, 17, "27143d")
    rect(0, 63, W, 2, "ad67cf")
    for _ in range(32):
        rect(rand(0, W), rand(65, 77), rand(2, 9), 1, "402260")
    # A retro terminal and its keyboard.
    rect(45, 54, 48, 11, "392459")
    rect(39, 12, 61, 44, "1a113c")
    rect(36, 16, 67, 36, "1a113c")
    rect(40, 14, 59, 40, "9d81de")
    rect(38, 17, 63, 33, "6f59af")
    rect(38, 16, 55, 37, "d8c7ff")
    rect(41, 14, 50, 2, "f5dcff")
    rect(43, 20, 45, 26, "614884")
    rect(45, 22, 41, 23, "101639")
    rect(48, 22, 35, 2, "222257")
    for x in (56, 71):
        rect(x, 29, 5, 8, "d0ff5c")
    rect(81, 49, 5, 2, "fb6fa7")
    rect(48, 57, 36, 5, "7a5baf")
    rect(50, 57, 30, 3, "bfa0fa")
    for j in range(8):
        rect(31 - j // 2, 61 + j, 56 + j, 1, "f0dafa" if j < 6 else "7e5ba0")
        if j % 2 and j < 6:
            for x in range(35, 85, 5):
                rect(x - j // 2, 61 + j, 3, 1, "6d52ab")
    # Fresh off the press. The three horizontal strokes are an abstract icon.
    for j in range(37):
        x = 105 - j // 5
        rect(x - 2, 27 + j, 31, 2, "45326c")
        rect(x, 26 + j, 27, 1, "fff8ff")
        if j < 8:
            rect(x + 18 + j, 26 + j, 9 - j, 1, "ba90ec")
        if j in (12, 13, 18, 19, 24, 25):
            rect(x + 4, 26 + j, 18 if j < 24 else 11, 1, "7454bf")
    for x, y in [(25, 30), (117, 14), (141, 49)]:
        rect(x - 3, y, 7, 1, "ffeead")
        rect(x, y - 4, 1, 9, "ffeead")
        rect(x - 1, y - 1, 3, 3, "ffeead")
    save("media")


def custom():
    begin("custom", ["080a33", "172366", "5f35b5", "da88fa"])
    glow(122, 17, 35, "7ec9ff")
    disk(122, 17, 9, "b1edff")
    disk(125, 14, 8, "345da1")
    stars(130, ["8b92ed", "dcdafa", "88c9ef"])
    for i in range(17):
        rect(22 + i, 18 - i // 2, 2, 1, "a6d7ff" if i < 8 else "6281df")
    ridge(
        [
            (0, 50),
            (14, 41),
            (31, 66),
            (59, 38),
            (95, 61),
            (127, 44),
            (134, 52),
            (151, 40),
            (160, 46),
        ],
        "5539ab",
    )
    ridge(
        [(0, 67), (19, 59), (52, 76), (105, 55), (119, 69), (147, 54), (160, 65)],
        "3b267c",
    )
    for x, y, w in [(28, 52, 24), (133, 60, 33), (74, 37, 63)]:
        for i in range(w):
            h = int((1 - abs(2 * i / w - 1)) * w * 0.49) + rand(3, 7)
            rect(x - w // 2 + i, y, 1, h, pick(["191641", "221950", "2e2163"]))
            rect(x - w // 2 + i, y + 2, 1, rand(1, 6), pick(["5234a4", "684bbd"]))
            rect(x - w // 2 + i, y - 1, 1, rand(2, 4), "60b5cd")
            rect(x - w // 2 + i, y - rand(1, 3), 1, 2, "afffb3")
        for i in [x - 6, x + 5]:
            pine(i, y - 1, max(8, w // 3) + rand(0, 4), "16214b")
        for i in range(5):
            for j in range(y, H):
                color = pick(["49cbed", "71cdff", "caedff"]) if j - y < 25 else "7b9adc"
                pixels[x + w // 4 + i, j] = color
    glow(59, 32, 11, "c4ff22")
    disk(59, 32, 2, "dcff66")
    save("custom")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    art, pixels = [], {}
    solar()
    portfolio()
    media()
    custom()
