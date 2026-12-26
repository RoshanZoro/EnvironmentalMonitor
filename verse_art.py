"""Draws the pictures for the Bible verse page into verse.bin. Only needed to change them: pip install numpy"""
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
W, H = 128, 64
QUILL = """
...........###.
.........#####.
.......##.###..
......##.####..
.....##.####...
.....#.####....
....#.####.....
....#.###......
...#.##........
...#...........
..#............
.#.............
#.............."""
CAPITAL = """
#################
.###############.
.................
.####..###..####.
##..##.#.#.##..##
#.##.#.#.#.#.##.#
#.#..#.#.#.#..#.#
##..##.#.#.##..##
.####.##.##.####.
......#...#......
...##.#.#.#.##...
..#.#.#.#.#.#.#..
..#..##.#.##..#..
...#.#.###.#.#...
....#########...."""
BASE = """
....#########....
.................
..#############..
.###############.
.................
#################
#################"""
CURL = """
...####.......
..#....#...##.
.#..##..#.#..#
.#.#..#.#.#.#.
.#.#....#.#...
..#.#..#..#...
...#.##..#....
....#...#..##.
.....###.##..."""
CORNER = """
.##.#.##..
####.####.
.###.###..
..#.#.#...
##.##.##..
##.##.##..
..........
.##.##....
.##.##....
..........
..##......
..##......"""
LEAF = """
....#....
.#.###.#.
.#######.
####.####
.###.###.
#.##.##.#
..#.#.#..
....#...."""
GRAPES = """
....#......
...##......
##.##.##.##
##.##.##.##
...........
.##.##.##..
.##.##.##..
...........
...##.##...
...##.##...
...........
.....##....
.....##...."""
SMALL = """
...#...
##.#.##
##.#.##
...#...
.##.##.
.##.##.
.......
...##..
...##.."""


def art(s):
    return np.array([[c == "#" for c in r] for r in s.split()])


def grow(m, diagonal=True):
    p = np.pad(m, 1)
    out = p.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if diagonal or not dx or not dy:
                out |= np.roll(np.roll(p, dy, 0), dx, 1)
    return out[1:-1, 1:-1]


def pack(m):
    """Columns of 8 pixels, lowest bit on top, like the display."""
    m = np.pad(m, ((0, -m.shape[0] % 8), (0, 0)))
    return b"".join(np.packbits(m[y:y + 8], axis=0, bitorder="little").tobytes() for y in range(0, m.shape[0], 8))


def stamp(a, m, x, y):
    """Put a drawing on top, with a black edge around it."""
    m = np.pad(m, 1)
    g = grow(m)
    for j, i in zip(*np.nonzero(g)):
        if 0 <= y + j - 1 < a.shape[0] and 0 <= x + i - 1 < a.shape[1]:
            a[y + j - 1, x + i - 1] = m[j, i]


def frame():
    """Two Roman pillars with a beam on top and grapes in the corners."""
    a = np.zeros((H, W), bool)
    a[0], a[1, 1:-1], a[13, 2:-2] = True, True, True
    p = np.zeros((H - 15, 17), bool)
    p[:15] = art(CAPITAL)
    p[16:, 4:13] = art("#.##.##.#")
    y, x = np.mgrid[0:H - 15, 0:17]
    p[16:, 10:13] = ((x + y) % 2 == 0)[16:, 10:13]
    p[-7:] = art(BASE)
    a[15:, :17] = a[15:, 111:] = p
    stamp(a, art(CORNER)[:, ::-1], 17, 15)
    stamp(a, art(CORNER), 101, 15)
    return a


def garland():
    a = np.zeros((24, 92), bool)
    for x in range(8, 84):
        u = (x - 8) / 75 * 2 % 1
        y = 4 + int(round(20 * u * (1 - u)))
        a[y, x] = True
        if x % 4 in (1, 3):
            a[y + x % 4 - 2, x:x + 2] = True
    for x in (4, 79):
        stamp(a, art(SMALL), x, 3)
    stamp(a, art(LEAF), 42, 0)
    stamp(a, art(GRAPES), 41, 8)
    return a


def font(name):
    """Per character: advance, then 12 columns of 16 pixels with the baseline at row 11."""
    widths, cells = bytearray(95), [np.zeros((16, 12), bool) for _ in range(95)]
    code, rows = 0, None
    for line in (HERE / "fonts" / name).read_text("latin1").splitlines():
        p = line.split()
        if not p:
            continue
        if p[0] == "ENCODING":
            code = int(p[1]) - 32
        elif p[0] == "DWIDTH":
            step = int(p[1])
        elif p[0] == "BBX":
            w, h, bx, by = map(int, p[1:])
        elif p[0] == "BITMAP":
            rows = []
        elif p[0] == "ENDCHAR":
            if 0 <= code < 95:
                widths[code] = step
                for y, r in enumerate(rows):
                    for x in range(w):
                        if int(r, 16) >> (4 * len(r) - 1 - x) & 1:
                            cells[code][11 - by - h + y, min(11, max(0, bx) + x)] = True
            rows = None
        elif rows is not None:
            rows.append(p[0])
    widths[0] += 1
    return bytes(widths), b"".join(pack(c) for c in cells)


def build():
    b = np.array([[0]])
    for _ in range(3):
        b = np.block([[4 * b, 4 * b + 2], [4 * b + 3, 4 * b + 1]])
    masks = b"".join(pack(b < 8 * k) for k in range(9))      # for fading
    q = np.pad(art(QUILL), ((1, 2), (1, 0)))
    regular, bold = font("timR10.bdf"), font("timB10.bdf")
    curl = np.pad(art(CURL), ((0, 7), (0, 0)))
    (HERE / "verse.bin").write_bytes(b"VA3" + regular[0] + bold[0] + pack(q) + pack(~grow(q)) + masks + regular[1] + bold[1]
                                     + pack(frame()) + pack(curl[:, ::-1]) + pack(curl) + pack(garland()))


if __name__ == "__main__":
    build()
