"""Draw the map around LAT, LON for the radar page:  python radar_map.py

Coast, rivers and town names come from OpenStreetMap. Only a box rounded to 0.1 degrees is sent, not your exact location.
"""
import json
import math
import pathlib
import time
import urllib.parse
import urllib.request

from config import LAT, LON, RADAR_KM

HERE = pathlib.Path(__file__).parent
OUT = HERE / "radar_map.bin"
KEY = ("v3 %s %s %s" % (LAT, LON, RADAR_KM)).encode()
SERVERS = "https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"
W, H = 128, 64
PX, PY = 66, 32                      # your location on the screen, same as in co2.py
CLOCK_BOX = (0, 0, 71, 12)


def world(lat, lon):
    size = 40075 * math.cos(math.radians(LAT)) / (RADAR_KM / W)
    return (lon + 180) / 360 * size, (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * size


def screen(p):
    (x, y), (ox, oy) = world(p["lat"], p["lon"]), world(LAT, LON)
    return x - ox + PX + .5, y - oy + PY + .5


def download():
    dlat = RADAR_KM / 222 + .02
    dlon = dlat * 1.15 / math.cos(math.radians(LAT))
    box = "%.1f,%.1f,%.1f,%.1f" % (math.floor((LAT - dlat) * 10) / 10, math.floor((LON - dlon) * 10) / 10,
                                   math.ceil((LAT + dlat) * 10) / 10, math.ceil((LON + dlon) * 10) / 10)
    q = ("[out:json][timeout:60];(way[natural=coastline](%s);way[waterway=river](%s););out geom;"
         "node[place~\"^(city|town|village)$\"](%s);out;" % (box, box, box))
    error = None
    for url in SERVERS * 2:
        try:
            r = urllib.request.Request(url, urllib.parse.urlencode({"data": q}).encode(), {"User-Agent": "radar-map"})
            with urllib.request.urlopen(r, timeout=70) as f:
                return json.load(f)["elements"]
        except (OSError, ValueError) as e:
            error = e
            time.sleep(3)
    raise OSError(error)


def draw(ways):
    pixels = set()
    for way in ways:
        pts = [screen(p) for p in way["geometry"] if p]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if max(x0, x1) < 0 or min(x0, x1) > W or max(y0, y1) < 0 or min(y0, y1) > H:
                continue
            n = int(2 * max(abs(x1 - x0), abs(y1 - y0))) + 1
            for i in range(n + 1):
                x, y = math.floor(x0 + (x1 - x0) * i / n), math.floor(y0 + (y1 - y0) * i / n)
                if 0 <= x < W and 0 <= y < H:
                    pixels.add((x, y))
    return thin(pixels)


def thin(m):
    """Zhang-Suen thinning, so every line is one pixel wide."""
    m = set(m)
    changed = True
    while changed:
        changed = False
        for a, b in ((4, 2), (0, 6)):
            gone = []
            for x, y in m:
                p = [(x + dx, y + dy) in m for dx, dy in
                     ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))]
                turns = sum(not p[i] and p[(i + 1) % 8] for i in range(8))
                if (2 <= sum(p) <= 6 and turns == 1 and not (p[0] and p[2] and p[4 if a == 4 else 6])
                        and not (p[4] and p[6] and p[2 if b == 2 else 0])):
                    gone.append((x, y))
            m.difference_update(gone)
            changed = changed or bool(gone)
    return m


def grow(m, diagonal=False):
    steps = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if diagonal or not (dx and dy)]
    return {(x + dx, y + dy) for x, y in m for dx, dy in steps if 0 <= x + dx < W and 0 <= y + dy < H}


def drop_short(m, least):
    left, keep = set(m), set()
    while left:
        part, todo = set(), [left.pop()]
        while todo:
            p = todo.pop()
            part.add(p)
            near = grow({p}, True) & left
            left -= near
            todo += near
        if len(part) >= least:
            keep |= part
    return keep


def load_font(name):
    font, rows, code = {}, None, 0
    for line in (HERE / "fonts" / name).read_text("latin-1").splitlines():
        if line.startswith("ENCODING"):
            code = int(line.split()[1])
        elif line.startswith("BBX"):
            width = int(line.split()[1])
        elif line == "BITMAP":
            rows = []
        elif line == "ENDCHAR":
            font[chr(code)] = {(x, y) for y, r in enumerate(rows) for x in range(width)
                               if int(r, 16) >> (len(r) * 4 - 1 - x) & 1}
            rows = None
        elif rows is not None:
            rows.append(line)
    return font, width


def word(text, x, y, font):
    glyphs, width = font
    return {(x + i * width + dx, y + dy) for i, c in enumerate(text) for dx, dy in glyphs[c]}


def bounds(m):
    xs, ys = [p[0] for p in m], [p[1] for p in m]
    return min(xs) - 1, min(ys) - 1, max(xs) + 2, max(ys) + 2


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def labels(towns, lines):
    """Your town next to the marker, then the two biggest places that still have a free spot."""
    small, big = load_font("spleen-5x8.bdf"), load_font("spleen-6x12.bdf")
    towns = [(t["tags"]["name"], *screen(t), int("".join(c for c in t["tags"].get("population", "") if c.isdigit()) or 0),
              t["tags"]["place"]) for t in towns if "name" in t["tags"]]
    text, taken = set(), [CLOCK_BOX, (PX - 5, PY - 5, PX + 6, PY + 6)]
    far = {"city": 0, "town": 0, "village": 8}
    home = min(towns, key=lambda t: math.hypot(t[1] - PX, t[2] - PY) + far[t[4]], default=None)
    if home and all(c in big[0] for c in home[0]):
        width = 6 * len(home[0])
        text |= word(home[0], PX + 6 if PX + 6 + width < W else max(0, PX - 5 - width), PY - 6, big)
        taken.append(bounds(text))
    done = 0
    for name, x, y, people, _ in sorted(towns, key=lambda t: -t[3]):
        if done == 2 or (home and name == home[0]) or not (0 <= x < W and 0 <= y < H) or any(c not in small[0] for c in name):
            continue
        best = None
        for dy in range(-10, 11, 2):
            for dx in range(-26, 27, 2):
                ink = word(name, int(x) - 5 * len(name) // 2 + dx, int(y) - 4 + dy, small)
                box = bounds(ink)
                if box[0] < 0 or box[1] < 0 or box[2] > W or box[3] > H or any(overlap(box, t) for t in taken):
                    continue
                hidden = sum(box[0] <= px < box[2] and box[1] <= py < box[3] for px, py in lines)
                cost = 3 * hidden + abs(dx) / 2 + abs(dy)
                if best is None or cost < best[0]:
                    best = cost, ink, box
        if best:
            text |= best[1]
            taken.append(best[2])
            done += 1
    blank = {(x, y) for b in taken[2:] for x in range(b[0], b[2]) for y in range(b[1], b[3])}
    return text, blank


def pack(pixels, width=W, height=H):
    b = bytearray(width * height // 8)
    for x, y in pixels:
        if 0 <= x < width and 0 <= y < height:
            b[(y >> 3) * width + x] |= 1 << (y & 7)
    return bytes(b)


def build():
    if OUT.exists() and OUT.read_bytes().endswith(KEY):
        return False
    found = download()
    coast = drop_short(draw(e for e in found if e.get("tags", {}).get("natural") == "coastline"), 6)
    rivers = drop_short(draw(e for e in found if e.get("tags", {}).get("waterway") == "river") - grow(coast), 14)
    lines = coast | rivers
    text, blank = labels([e for e in found if e["type"] == "node"], lines)
    disc = {(x, y): math.hypot(x - PX, y - PY) for x in range(W) for y in range(H)}
    text = {p for p in text if disc[p] >= 4.3} | {p for p, d in disc.items() if 1.2 < d < 3.3}
    blank |= {p for p, d in disc.items() if d < 4.3}
    OUT.write_bytes(pack(lines) + pack(grow(lines)) + pack(text) + pack(blank) + KEY)
    return True


if __name__ == "__main__":
    print("map drawn" if build() else "map is up to date")
