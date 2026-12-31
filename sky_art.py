"""Makes sky.bin (moon, planets, stars, nebulae, events until 2036) for the sky pages.

Only needed to change it:  pip install numpy pillow ephem  then  python sky_art.py
"""
import json
import math
import pathlib
import struct
import urllib.request

import ephem
import numpy as np
from PIL import Image

here = pathlib.Path(__file__).parent
src = here / "sky-src"
TEX = "https://www.solarsystemscope.com/textures/download/"
CEL = "https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/"
PLANETS = ("mercury", "venus_atmosphere", "mars", "jupiter", "saturn")
RADIUS = (24, 24, 24, 24, 14)
TILT = (0, 3, 25, 3, 0)
CONTRAST = (1.1, 0.6, 1.7, 1.15, 0.6)
BRIGHT = (0.66, 0.8, 0.72, 0.66, 0.5)
SHOWN = ("Ori Tau Gem Leo UMa Cas Cyg Lyr Peg Sco Boo Vir Aql Sgr Cru Cen "      # famous ones first, see FAMOUS in sky.py
         "UMi Cep Dra And Per Aur CMa CMi CrB Her Oph Cap Aqr Psc Ari Cet Eri Lep Hya Crv Del Lib Cnc "
         "Car Vel Pup Gru PsA Phe TrA Pav Lup").split()
DEEP = (                         # name, right ascension in hours, declination, Galaxy / Cluster / Nebula
    ("Andromeda", 0.712, 41.27, "G"), ("Triangulum", 1.564, 30.66, "G"), ("Double Cluster", 2.333, 57.13, "C"),
    ("Pleiades", 3.790, 24.11, "C"), ("Hyades", 4.450, 15.87, "C"), ("Crab Nebula", 5.575, 22.01, "N"),
    ("Orion Nebula", 5.588, -5.39, "N"), ("Rosette", 6.530, 4.95, "N"), ("Beehive", 8.670, 19.67, "C"),
    ("Bode's Galaxy", 9.926, 69.07, "G"), ("Sombrero", 12.666, -11.62, "G"), ("Whirlpool", 13.498, 47.20, "G"),
    ("Hercules Clus.", 16.695, 36.46, "C"), ("Ptolemy Clus.", 17.898, -34.79, "C"), ("Lagoon Nebula", 18.060, -24.38, "N"),
    ("Eagle Nebula", 18.313, -13.79, "N"), ("Ring Nebula", 18.893, 33.03, "N"), ("Dumbbell", 19.994, 22.72, "N"),
    ("North America", 20.980, 44.50, "N"), ("Pegasus Clus.", 21.500, 12.17, "C"), ("Helix Nebula", 22.494, -20.84, "N"),
    ("Sculptor Gal.", 0.793, -25.29, "G"), ("Omega Centauri", 13.446, -47.48, "C"), ("Centaurus A", 13.425, -43.02, "G"),
    ("Carina Nebula", 10.750, -59.87, "N"), ("Jewel Box", 12.893, -60.37, "C"), ("Large M. Cloud", 5.392, -69.76, "G"),
    ("Small M. Cloud", 0.877, -72.80, "G"))
OBSERVER = ("52.2", "5.2")       # middle of the Netherlands: which eclipses and close meetings can be seen
YEARS = 2026, 2036


def source(name, base):
    src.mkdir(exist_ok=True)
    p = src / name
    if not p.exists():
        with urllib.request.urlopen(urllib.request.Request(base + name, headers={"User-Agent": "curl/8"})) as r:
            p.write_bytes(r.read())
    return p


def grey(name):
    return Image.open(source("2k_%s.jpg" % name, TEX)).convert("L")


def sharpen(a, amount):
    p = np.pad(a, 1, mode="edge")
    soft = sum(p[1 + dy:p.shape[0] - 1 + dy, 1 + dx:p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) / 9
    return a + amount * (a - soft)


def moon():
    r = 30
    a = np.asarray(grey("moon"), float) / 255
    big = 8
    c = (np.arange(2 * r * big) + 0.5) / (r * big) - 1
    x, y = np.meshgrid(c, c)
    z = np.sqrt(np.maximum(0, 1 - x * x - y * y))
    u = ((np.arctan2(x, z) / (2 * np.pi) + 0.5) * 2048).astype(int) % 2048
    v = np.clip(((np.arcsin(np.clip(y, -1, 1)) / np.pi + 0.5) * 1024).astype(int), 0, 1023)
    d = a[v, u].reshape(2 * r, big, 2 * r, big).mean((1, 3))
    inside = (x * x + y * y < 1).reshape(2 * r, big, 2 * r, big).mean((1, 3)) > 0.5
    lo, hi = np.percentile(d[inside], (3, 97))
    d = np.clip((sharpen(d, 0.9) - lo) / (hi - lo), 0, 1)
    d = 0.16 + 0.84 * d ** 0.9
    return bytes(np.where(inside, np.clip(d * 254, 1, 254), 0).astype("uint8"))


def globe(name, r, tilt, contrast, bright):
    a = np.asarray(grey(name).resize((96, 48), Image.BOX), float) / 255
    a = sharpen(a, 0.8)
    mid = np.median(a)
    lo, hi = np.percentile(a, (2, 98))
    a = np.clip(bright + contrast * (a - mid) / max(hi - lo, 0.05) * 0.8, 0, 1)
    tex = (a * 15 + 0.5).astype(int)
    lut = b""
    widths = []
    t = math.radians(tilt)
    for j in range(2 * r):
        y = (j + 0.5) / r - 1
        w = int(math.sqrt(1 - y * y) * r + 0.5)
        widths.append(w)
        for i in range(r - w, r + w):
            x = (i + 0.5) / r - 1
            z = math.sqrt(max(0, 1 - x * x - y * y))
            xx, yy = x * math.cos(t) + y * math.sin(t), y * math.cos(t) - x * math.sin(t)
            lat = min(47, max(0, int((math.asin(max(-1, min(1, yy))) / math.pi + 0.5) * 48)))
            lon = min(47, max(0, int((math.atan2(xx, z) / math.pi + 0.5) * 48)))
            lut += struct.pack("<H", lon | lat << 6 | min(15, int(z * 16)) << 12)
    return bytes([r]) + bytes(widths) + lut + (tex[:, 0::2] | tex[:, 1::2] << 4).astype("uint8").tobytes()


def vector(ra, dec, scale=16000):
    """Star position in 2030: the sky slowly shifts, half a pixel since 2000."""
    ra, dec = math.radians(ra), math.radians(dec)
    v = np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])
    a, b = math.radians(0.1922), math.radians(0.1670)
    rz = lambda q: np.array([[math.cos(q), -math.sin(q), 0], [math.sin(q), math.cos(q), 0], [0, 0, 1]])
    ry = np.array([[math.cos(b), 0, -math.sin(b)], [0, 1, 0], [math.sin(b), 0, math.cos(b)]])
    return rz(a) @ ry @ rz(a) @ v * scale


def stars():
    S = [(*f["geometry"]["coordinates"], f["properties"]["mag"])
         for f in json.loads(source("stars.6.json", CEL).read_text("utf-8"))["features"]]
    lines = {f["id"]: f["geometry"]["coordinates"]
             for f in json.loads(source("constellations.lines.json", CEL).read_text("utf-8"))["features"]}
    names = {f["id"]: f["properties"]["name"]
             for f in json.loads(source("constellations.json", CEL).read_text("utf-8"))["features"]}
    pos = np.array([vector(a, d, 1) for a, d, _ in S])
    keep = {i for i, (a, d, m) in enumerate(S) if m <= 3.6}
    strips = {}
    for c in SHOWN:
        pairs = []
        for strip in lines[c]:
            ids = [int(np.argmax(pos @ vector(a, d, 1))) for a, d in strip]
            pairs += [p for p in zip(ids, ids[1:]) if p[0] != p[1]]
        strips[c] = pairs
        keep |= {i for p in pairs for i in p}
    order = sorted(keep, key=lambda i: S[i][2])
    index = {i: n for n, i in enumerate(order)}
    rec = b"".join(struct.pack("<hhhBB", *(int(round(q)) for q in pos[i] * 16000), int((S[i][2] + 2) * 25), n % 7)
                   for n, i in enumerate(order))
    pairs, con = b"", b""
    for c in SHOWN:
        mid = pos[[i for p in strips[c] for i in p]].sum(0)
        mid = mid / np.linalg.norm(mid) * 16000
        con += struct.pack("<hhhHH14s", *(int(q) for q in mid), len(pairs) // 4, len(strips[c]), names[c].replace(" Borealis", "").replace("\u00f6", "o").encode("ascii"))
        for p in strips[c]:
            pairs += struct.pack("<HH", index[p[0]], index[p[1]])
    assert 8 * len(order) + 6 * len(SHOWN) <= 6144, "does not fit in radar_buf"
    print(len(order), "stars,", len(pairs) // 4, "lines,", len(SHOWN), "constellations")
    return struct.pack("<HHH", len(order), len(pairs) // 4, len(SHOWN)) + rec + pairs + con


def deep():
    out = b""
    for name, ra, dec, kind in DEEP:
        out += struct.pack("<hhhB14s", *(int(round(q)) for q in vector(ra * 15, dec)), "GCN".index(kind), name.encode())
    return bytes([len(DEEP)]) + out


MOON, ECLIPSE, METEOR, SEASON, MEET, PLANET = range(6)


def events():
    E = []
    unix = lambda d: int(round((ephem.Date(d) - ephem.Date("1970/1/1")) * 86400))
    add = lambda d, kind, text: E.append((unix(d), kind, text))
    start, end = ephem.Date("%d/12/1" % YEARS[0]), ephem.Date("%d/1/1" % (YEARS[1] + 1))
    ob = ephem.Observer()
    ob.lat, ob.lon = OBSERVER

    def topo(body, d):
        ob.date = d
        body.compute(ob)
        return body

    def lon(body, d):
        body.compute(d, epoch=d)
        return math.degrees(ephem.Ecliptic(body, epoch=d).lon)

    def root(f, a, b):
        fa = f(a)
        for _ in range(40):
            m = (a + b) / 2
            if (f(m) > 0) == (fa > 0):
                a = m
            else:
                b = m
        return a

    def least(f, a, b):
        for _ in range(60):
            p, q = a + (b - a) / 3, b - (b - a) / 3
            if f(p) < f(q):
                b = q
            else:
                a = p
        return a

    wrap = lambda x: (x + 180) % 360 - 180
    sun, mo = ephem.Sun(), ephem.Moon()
    d = start
    while d < end:
        n = ephem.next_new_moon(d)
        f = ephem.next_full_moon(n)
        add(n, MOON, "New moon")
        add(ephem.next_first_quarter_moon(n), MOON, "First quarter")
        add(ephem.next_last_quarter_moon(f), MOON, "Last quarter")
        mo.compute(f)
        add(f, MOON, "Full supermoon" if mo.earth_distance * 149597870.7 < 360000 else "Full moon")

        def apart(t):
            return float(ephem.separation(topo(sun, t), topo(mo, t)))
        t = least(apart, n - 0.15, n + 0.15)
        topo(sun, t), topo(mo, t)
        size = (sun.radius + mo.radius - apart(t)) / (2 * sun.radius)
        if size > 0.05 and sun.alt > 0:
            add(t, ECLIPSE, "Solar eclipse {}%".format(int(size * 100)))

        def shadow(t):
            sun.compute(t), mo.compute(t)
            return float(ephem.separation((sun.ra + math.pi, -sun.dec), (mo.ra, mo.dec)))
        t = least(shadow, f - 0.2, f + 0.2)
        s = shadow(t)
        umbra = 1.02 * (math.asin(6378 / (mo.earth_distance * 149597870.7)) + math.radians(8.8 / 3600)) - sun.radius
        size = (umbra + mo.radius - s) / (2 * mo.radius)
        topo(mo, t)
        if size > 0.02 and mo.alt > math.radians(-3):
            add(t, ECLIPSE, "Total lunar eclipse" if size >= 1 else "Lunar eclipse {}%".format(int(size * 100)))
        d = f + 5
    for t in np.arange(float(start), float(end), 1.0):
        a, b = lon(sun, t), lon(sun, t + 1)
        for name, at in (("Quadrantid meteors", 283.15), ("Lyrid meteors", 32.32), ("Eta Aquariids", 45.5),
                         ("Perseid meteors", 140.0), ("Orionid meteors", 208.0), ("Leonid meteors", 235.27),
                         ("Geminid meteors", 262.2), ("Ursid meteors", 270.7)):
            # the catalogue gives J2000 longitudes, these are of the date
            at += (t - 36525) / 36525 * 1.397
            if wrap(a - at) < 0 <= wrap(b - at):
                add(root(lambda q: wrap(lon(sun, q) - at), t, t + 1), METEOR, name)
        k = int(b // 30)
        if int(a // 30) != k:
            when = root(lambda q: wrap(lon(sun, q) - k * 30), t, t + 1)
            if k % 3 == 0:
                add(when, SEASON, ("March equinox", "June solstice", "Sept equinox", "Dec solstice")[k // 3])
    P = [ephem.Mercury(), ephem.Venus(), ephem.Mars(), ephem.Jupiter(), ephem.Saturn(), ephem.Uranus(), ephem.Neptune()]
    for i, p in enumerate(P):
        elong = lambda t: wrap(lon(p, t) - lon(sun, t))
        prev = None
        for t in np.arange(float(start), float(end), 1.0):
            e = elong(t)
            if prev:
                if i > 1 and abs(e) > 90 and (e > 0) != (prev[0] > 0):
                    add(root(elong, t - 1, t), PLANET, p.name + " opposition")
                if i < 2 and abs(prev[0]) > abs(e) and abs(prev[0]) >= abs(prev[1]) and abs(prev[0]) > 15:
                    add(least(lambda q: -abs(elong(q)), t - 2, t), PLANET, "See " + p.name + (" at dusk" if e > 0 else " at dawn"))
            prev = (e, prev[0] if prev else 0)
    for i, p in enumerate(P[:5]):
        for q, limit, step in [(o, 1.2, 1.0) for o in P[i + 1:5]] + [(mo, 2.0, 0.1)]:
            sep = lambda t: math.degrees(ephem.separation(topo(p, t), topo(q, t)))
            T = np.arange(float(start), float(end), step)
            D = [sep(t) for t in T]
            for k in range(1, len(T) - 1):
                if D[k] <= D[k - 1] and D[k] < D[k + 1] and D[k] < limit + (3 if q is mo else 1):
                    t = least(sep, T[k - 1], T[k + 1])
                    lon(p, t)
                    away = math.degrees(ephem.separation(topo(p, t), topo(sun, t)))
                    if sep(t) < limit and away > 18:
                        add(t, MEET, ("Moon near " + p.name) if q is mo else p.name + " + " + q.name)
    E = sorted(set(E))
    assert max(len(e[2]) for e in E) <= 19
    (src / "events.txt").write_text("\n".join("%s  %s" % (ephem.Date(ephem.Date("1970/1/1") + t / 86400), s) for t, _, s in E))
    print(len(E), "events")
    return struct.pack("<H", len(E)) + b"".join(struct.pack("<IB19s", t, k, s.encode()) for t, k, s in E)


def build():
    parts = [moon()] + [globe(*a) for a in zip(PLANETS, RADIUS, TILT, CONTRAST, BRIGHT)] + [stars(), deep(), events()]
    at = 3 + 4 * len(parts)
    head = b"SK3"
    for p in parts:
        head += struct.pack("<I", at)
        at += len(p)
    (here / "sky.bin").write_bytes(head + b"".join(parts))
    print("sky.bin", at, "bytes; sections", [len(p) for p in parts])


if __name__ == "__main__":
    build()
