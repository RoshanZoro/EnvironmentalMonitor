import framebuf, math, micropython, random, struct, time
from array import array

MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WINDS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
BODIES = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune", "Sun", "Moon")
EARTH, SATURN, SUN, MOON = 2, 5, 8, 9
FAMOUS = 16              # the first constellations in sky.bin are preferred
AU_KM = 149.6            # million km

# JPL mean elements 1800-2050: a, e, I, longitude at J2000 and per day (1e-7 degrees), perihelion, node
ORBITS = (
    (0.387099, 0.205636, 7.00498, 2522503235, 40923388, 77.45780, 48.33077),
    (0.723336, 0.006777, 3.39468, 1819790995, 16021305, 131.60247, 76.67984),
    (1.000003, 0.016711, 0.0, 1004645717, 9856091, 102.93768, 0.0),
    (1.523710, 0.093394, 1.84969, 3554465679, 5240329, -23.94363, 49.55954),
    (5.202887, 0.048386, 1.30440, 343964405, 830868, 14.72848, 100.47391),
    (9.536676, 0.053862, 2.48599, 499542442, 334701, 92.59888, 113.66242),
    (19.18917, 0.047257, 0.77264, 3132381045, 117312, 170.95428, 74.01693),
    (30.06992, 0.008590, 1.77004, 3048799703, 59811, 44.96476, 131.78423),
)
MOON_LON = ((6.289, 0, 0, 1, 0), (1.274, 2, 0, -1, 0), (0.658, 2, 0, 0, 0), (0.214, 0, 0, 2, 0), (-0.186, 0, 1, 0, 0),
            (-0.114, 0, 0, 0, 2), (0.059, 2, 0, -2, 0), (0.057, 2, -1, -1, 0), (0.053, 2, 0, 1, 0), (0.046, 2, -1, 0, 0),
            (-0.041, 0, 1, -1, 0), (-0.035, 1, 0, 0, 0), (-0.030, 0, 1, 1, 0))
MOON_LAT = ((5.128, 0, 0, 0, 1), (0.281, 0, 0, 1, 1), (0.278, 0, 0, 1, -1), (0.173, 2, 0, 0, -1), (0.055, 2, 0, -1, 1),
            (0.046, 2, 0, -1, -1), (0.033, 2, 0, 0, 1), (0.017, 0, 0, 2, 1))
RAD = math.pi / 180


def turn(at0, rate, t):
    """Angle in degrees after t seconds. In whole numbers, the decimals of the Pico are too coarse for this."""
    return (at0 + rate * t // 86400) % 3600000000 / 10000000


def wrap(a):
    return (a + 180) % 360 - 180


def far(km):
    return "{:.0f}M km".format(km) if km < 1000 else "{:.1f}B km".format(km / 1000)


j2000_0 = 946728000 - 69


def j2000(utc):
    return utc - j2000_0


def helio(p, t):
    a, e, inc, l0, rate, peri, node = ORBITS[p]
    m = wrap(turn(l0, rate, t) - peri) * RAD
    ea = m + e * math.sin(m)
    for _ in range(4):
        ea -= (ea - e * math.sin(ea) - m) / (1 - e * math.cos(ea))
    x = a * (math.cos(ea) - e)
    y = a * math.sqrt(1 - e * e) * math.sin(ea)
    r = math.sqrt(x * x + y * y)
    u = math.atan2(y, x) + (peri - node) * RAD
    n, i = node * RAD, inc * RAD
    return (r * (math.cos(n) * math.cos(u) - math.sin(n) * math.sin(u) * math.cos(i)),
            r * (math.sin(n) * math.cos(u) + math.cos(n) * math.sin(u) * math.cos(i)),
            r * math.sin(u) * math.sin(i))


def ecliptic(p, t):
    """Longitude and latitude in degrees, distance in AU, as seen from Earth."""
    shift = t / 3155760000 * 1.397
    if p == MOON:
        lon = turn(2183164477, 131763964, t)
        d, m = turn(2978501921, 121907491, t), turn(3575291092, 9856003, t)
        mm, f = turn(1349633964, 130649930, t), turn(932720950, 132293502, t)
        lat = 0
        for k, a, b, c, g in MOON_LON:
            lon += k * math.sin((a * d + b * m + c * mm + g * f) % 360 * RAD)
        for k, a, b, c, g in MOON_LAT:
            lat += k * math.sin((a * d + b * m + c * mm + g * f) % 360 * RAD)
        km = (385001 - 20905 * math.cos(mm * RAD) - 3699 * math.cos((2 * d - mm) % 360 * RAD)
              - 2956 * math.cos(2 * d % 360 * RAD) - 570 * math.cos(2 * mm % 360 * RAD))
        return lon % 360, lat, km / 149600000
    ex, ey, ez = helio(EARTH, t)
    x, y, z = (0, 0, 0) if p == SUN else helio(p, t)
    x, y, z = x - ex, y - ey, z - ez
    r = math.sqrt(x * x + y * y + z * z)
    return (math.atan2(y, x) / RAD + shift) % 360, math.asin(z / r) / RAD, r


def equator(lon, lat):
    lon, lat = lon * RAD, lat * RAD
    s, c = 0.39770, 0.91752
    x, y, z = math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)
    return math.atan2(y * c - z * s, x) / RAD % 360, math.asin(max(-1, min(1, y * s + z * c))) / RAD


def sidereal(t, east):
    return (turn(2804606184, 3609856473, t - 69) + east) % 360


def altaz(ra, dec, t, lat, east):
    h, d, f = (sidereal(t, east) - ra) * RAD, dec * RAD, lat * RAD
    alt = math.asin(max(-1, min(1, math.sin(f) * math.sin(d) + math.cos(f) * math.cos(d) * math.cos(h))))
    az = math.atan2(-math.cos(d) * math.sin(h), math.sin(d) * math.cos(f) - math.cos(d) * math.cos(h) * math.sin(f))
    return alt / RAD, az / RAD % 360


def altitude(p, t, lat, east):
    return altaz(*equator(*ecliptic(p, t)[:2]), t, lat, east)


def crossing(p, t, lat, east, up, h0=None):
    """Next time a body rises or sets, None if it does not."""
    if h0 is None:
        h0 = 0.12 if p == MOON else -0.83 if p == SUN else -0.57
    at = t
    for i in range(5):
        lon, la, _ = ecliptic(p, at)
        ra, dec = equator(lon, la)
        c = ((math.sin(h0 * RAD) - math.sin(lat * RAD) * math.sin(dec * RAD))
             / (math.cos(lat * RAD) * math.cos(dec * RAD)))
        if not -1 < c < 1:
            return None
        h = math.acos(c) / RAD * (-1 if up else 1)
        d = (ra + h - sidereal(at, east)) % 360
        if i and d > 180:
            d -= 360
        at += int(d * 239.345)
    return at if at >= t - 60 else crossing(p, t + 7200, lat, east, up, h0) if t - at > 60 else at


def unit(p, t):
    ra, dec = equator(*ecliptic(p, t)[:2])
    ra, dec = ra * RAD, dec * RAD
    return math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


# how far the sun must be below the planet, in degrees, before the eye can find it in the twilight
TWILIGHT = {0: 11, 1: 6, 3: 13, 4: 10, 5: 13}


EYE = 0, 1, 3, 4, 5      # planets that can be seen without a telescope
CLOUDS_MAX = 60          # % of the sky covered: more than this and a planet counts as not visible
# start of the name in the events list: name, where they come from (RA, dec), number per hour in a perfect sky,
# how fast it drops per day around the peak (powers of 10)
SHOWERS = {"Quad": ("Quadrantids", 230, 49, 110, 1.8), "Lyri": ("Lyrids", 271, 34, 18, 0.22),
           "Eta ": ("Eta Aquarids", 338, -1, 50, 0.08), "Pers": ("Perseids", 48, 58, 100, 0.2),
           "Orio": ("Orionids", 95, 16, 20, 0.12), "Leon": ("Leonids", 152, 22, 15, 0.39),
           "Gemi": ("Geminids", 112, 33, 150, 0.39), "Ursi": ("Ursids", 217, 76, 10, 0.6)}
LOWEST = 7               # degrees above the horizon, lower down houses and trees are in the way


def compass(az):
    return WINDS[int((az + 22.5) // 45) % 8]


def height(alt):
    return "low" if alt < 20 else "mid" if alt < 45 else "high"


def moon_age(t):
    """Degrees the moon is ahead of the sun: 0 new, 180 full."""
    return (ecliptic(MOON, t)[0] - ecliptic(SUN, t)[0]) % 360


def phase_name(age):
    if min(age, 360 - age) < 6:
        return "New", "moon"
    if abs(age - 180) < 6:
        return "Full", "moon"
    if abs(age - 90) < 6:
        return "First", "quarter"
    if abs(age - 270) < 6:
        return "Last", "quarter"
    return "Waxing" if age < 180 else "Waning", "crescent" if min(age, 360 - age) < 90 else "gibbous"


BAYER = bytes((0, 48, 12, 60, 3, 51, 15, 63, 32, 16, 44, 28, 35, 19, 47, 31, 8, 56, 4, 52, 11, 59, 7, 55,
               40, 24, 36, 20, 43, 27, 39, 23, 2, 50, 14, 62, 1, 49, 13, 61, 34, 18, 46, 30, 33, 17, 45, 29,
               10, 58, 6, 54, 9, 57, 5, 53, 42, 26, 38, 22, 41, 25, 37, 21))


@micropython.viper
def draw_moon(art: ptr8, out: ptr8, bayer: ptr8, cx: int, cy: int, light: ptr32, px: int, py: int):
    """light: where the sun is (right, up, towards us), px, py: where the moon's north is. All x 256, light + 256."""
    sx, sy, sz = light[0] - 256, light[1] - 256, light[2] - 256
    for j in range(60):
        y = 59 - 2 * j
        for i in range(60):
            x = 2 * i - 59
            left = 3600 - x * x - y * y
            if left < 0:
                continue
            col = (((x * py - y * px) >> 8) + 60) >> 1
            row = (60 - ((x * px + y * py) >> 8)) >> 1
            if col < 0 or col > 59 or row < 0 or row > 59:
                continue
            a = art[row * 60 + col]
            if not a:
                continue
            z = 0
            bit = 32
            while bit:
                if (z + bit) * (z + bit) <= left:
                    z += bit
                bit >>= 1
            shine = (x * sx + y * sy + z * sz) >> 5
            shine = 256 if shine > 256 else shine
            qx, qy = cx + i - 30, cy + j - 30
            if shine > 0 and (a * shine >> 10) > bayer[(qy & 7) * 8 + (qx & 7)]:
                out[(qy >> 3) * 128 + qx] |= 1 << (qy & 7)


@micropython.viper
def draw_globe(art: ptr8, out: ptr8, bayer: ptr8, cx: int, cy: int, spin: int, light: ptr32, south: int):
    """light as in draw_moon, without up. south: turned upside down."""
    s, c = light[0] - 256, 256 - light[2]
    r = art[0]
    lut = 1 + 2 * r
    n = 0
    for j in range(2 * r):
        n += 2 * art[1 + j]
    tex = lut + 2 * n
    for j in range(2 * r):
        w = art[1 + j]
        y = cy + r - 1 - j if south else cy - r + j
        for i in range(0 - w, w):
            v = art[lut] | art[lut + 1] << 8
            lut += 2
            z = v >> 12
            lon = (v & 63) + spin
            lon = lon - 96 if lon >= 96 else lon
            a = art[tex + ((v >> 6) & 63) * 48 + (lon >> 1)]
            a = a >> 4 if lon & 1 else a & 15
            shine = (((2 * i + 1) * s * 8 // r) - z * c) >> 2
            shine = 256 if shine > 256 else shine
            x = cx - 1 - i if south else cx + i
            if shine > 0 and (a * (7 + z) * shine >> 10) > bayer[(y & 7) * 8 + (x & 7)] + 4:
                out[(y >> 3) * 128 + x] |= 1 << (y & 7)


@micropython.viper
def draw_stars(rec: ptr8, n: int, mat: ptr32, hor: ptr32, out: ptr8, beat: int):
    """The matrices are passed 16384 too high: a viper pointer reads no negative numbers on a PC."""
    r16 = ptr16(rec)
    a0, a1, a2 = mat[0] - 16384, mat[1] - 16384, mat[2] - 16384
    b0, b1, b2 = mat[3] - 16384, mat[4] - 16384, mat[5] - 16384
    c0, c1, c2 = mat[6] - 16384, mat[7] - 16384, mat[8] - 16384
    h0, h1, h2 = hor[0] - 16384, hor[1] - 16384, hor[2] - 16384
    for k in range(n):
        x, y, z = r16[4 * k], r16[4 * k + 1], r16[4 * k + 2]
        x = x - 65536 if x > 32767 else x
        y = y - 65536 if y > 32767 else y
        z = z - 65536 if z > 32767 else z
        if x * h0 + y * h1 + z * h2 < 0:
            continue
        depth = (x * c0 + y * c1 + z * c2) >> 14
        if depth < 0:
            continue
        depth += 16000
        px = 64 + ((x * a0 + y * a1 + z * a2) >> 14) * 108 // depth
        py = 32 - ((x * b0 + y * b1 + z * b2) >> 14) * 108 // depth
        if px < 2 or px > 125 or py < 2 or py > 60:
            continue
        m = rec[8 * k + 6]
        dim = (beat + k) & 15 == 0
        out[(py >> 3) * 128 + px] |= 1 << (py & 7)
        if m < 105 and not dim:
            out[(py >> 3) * 128 + px + 1] |= 1 << (py & 7)
            q = py + 1
            out[(q >> 3) * 128 + px] |= 1 << (q & 7)
            out[(q >> 3) * 128 + px + 1] |= 1 << (q & 7)
        if m < 72 and not dim:
            q = py - 1
            out[(q >> 3) * 128 + px] |= 1 << (q & 7)
            out[(q >> 3) * 128 + px + 1] |= 1 << (q & 7)
            q = py + 2
            out[(q >> 3) * 128 + px] |= 1 << (q & 7)
            out[(q >> 3) * 128 + px + 1] |= 1 << (q & 7)
            for q in range(py, py + 2):
                out[(q >> 3) * 128 + px - 1] |= 1 << (q & 7)
                out[(q >> 3) * 128 + px + 2] |= 1 << (q & 7)


@micropython.viper
def draw_curtain(out: ptr8, bayer: ptr8, shape: ptr8):
    """Aurora: per column the lower edge, the height and the brightness."""
    for x in range(60):
        base, high, power = shape[3 * x], shape[3 * x + 1], shape[3 * x + 2]
        for k in range(high):
            y = base - k
            if y >= 0 and (high - k) * power // high > bayer[(y & 7) * 8 + (x & 7)]:
                out[(y >> 3) * 128 + x] |= 1 << (y & 7)


class Sky:
    def __init__(self, oled, font, buf, lat, east, offset):
        self.o, self.font, self.buf, self.lat, self.east, self.offset = oled, font, buf, lat, east, offset
        with open("sky.bin", "rb") as f:
            if f.read(3) != b"SK3":
                raise ValueError("sky.bin")
            self.at = struct.unpack("<9I", f.read(36))
        self.mat, self.hor = array("i", [0] * 9), array("i", [0] * 3)
        self.planet = -1
        self.clouds = None         # start of the forecast (UTC), % of clouds per hour
        self.now_up, self.turn = set(), 0
        self.kp = None             # start of the aurora forecast (UTC), Kp x 10 per 3 hours
        self.aurora = self.meteors = None
        f, k = lat * RAD, (east + 72.7) * RAD          # distance to the magnetic pole, for the aurora
        self.magnetic = abs(math.asin(math.sin(f) * 0.9871 + math.cos(f) * 0.1599 * math.cos(k)) / RAD)
        self.data = None

    def open(self, page, utc):
        (self.moon_open, self.planet_open, self.stars_open, self.events_open, self.meteors_open, self.aurora_open)[page](utc)

    def draw(self, page, ms):
        (self.moon_draw, self.planet_draw, self.stars_draw, self.events_draw, self.meteors_draw, self.aurora_draw)[page](ms)

    def text(self, s, x, y, c=1):
        for ch in s:
            if ch == "*":
                self.o.rect(x, y, 3, 3, c)
            elif ch != " ":
                k = 5 * (ord(ch) - 32)
                g = bytearray(self.font[k:k + 5])
                if not c:
                    for i in range(5):
                        g[i] ^= 255
                self.o.blit(framebuf.FrameBuffer(g, 5, 8, framebuf.MONO_VLSB), x, y, 0 if c else 1)
            x += 5
        return x

    def mid(self, s, y):
        self.text(s, (129 - 5 * len(s)) // 2, y)

    def clock(self, utc):
        if utc is None:
            return "--:--"
        u = (utc + self.offset(utc)) % 86400 // 60
        return "{:02d}:{:02d}".format(u // 60, u % 60)

    def day(self, utc):
        lt = time.localtime(utc + self.offset(utc))
        return "{} {}".format(lt[2], MONTHS[lt[1] - 1])

    def disc(self, x, y, r, c=1):
        self.o.ellipse(x, y, r, r, c, True)

    def load(self, part, size=None):
        with open("sky.bin", "rb") as f:
            f.seek(self.at[part])
            f.readinto(memoryview(self.buf)[:size] if size else self.buf)

    def events(self, utc, n, kind=None):
        out = []
        with open("sky.bin", "rb") as f:
            f.seek(self.at[8])
            lo, hi = 0, struct.unpack("<H", f.read(2))[0]
            end = hi
            while lo < hi:
                m = (lo + hi) // 2
                f.seek(self.at[8] + 2 + 24 * m)
                if struct.unpack("<I", f.read(4))[0] < utc:
                    lo = m + 1
                else:
                    hi = m
            f.seek(self.at[8] + 2 + 24 * lo)
            while lo < end and len(out) < n:
                t, k, s = struct.unpack("<IB19s", f.read(24))
                s = s.rstrip(b"\0").decode()
                if kind is None or s.startswith(kind):
                    out.append((t, k, s))
                lo += 1
        return out

    def times(self, up, down):
        return [s + self.clock(at) for at, s in sorted(((up or 0, "rises "), (down or 0, "sets  ")))
                ] if up and down else ["rises --:--", "sets  --:--"]

    def zenith(self, t):
        th, f = sidereal(t, self.east) * RAD, self.lat * RAD
        return math.cos(f) * math.cos(th), math.cos(f) * math.sin(th), math.sin(f)

    def cover(self, t):
        if self.clouds:
            h = (t + j2000_0 - self.clouds[0]) // 3600
            if 0 <= h < len(self.clouds[1]):
                return self.clouds[1][h]

    def look(self):
        """Checks one thing per call, returns which of these pages have something to show: planet, meteors, aurora."""
        k = self.turn % 7
        self.turn += 1
        t = j2000(int(time.time()))
        if k < 5:
            (self.now_up.add if self.window(EYE[k], t, 3600) else self.now_up.discard)(EYE[k])
        elif k == 5:
            self.meteors = self.meteor_window(t)
        else:
            self.aurora = self.aurora_window(t)
        return bool(self.now_up), bool(self.meteors), bool(self.aurora)

    def hint(self):
        """For the night screen."""
        t = j2000(int(time.time()))
        for w, s in ((self.aurora, "Aurora now"), (self.meteors, "Meteors now")):
            if w and w[0] <= t < w[1]:
                return s

    def dark(self, t):
        """Function for the height of the sun in the 24 hours after t."""
        c, d = unit(SUN, t), unit(SUN, t + 86400)

        def sun(at):
            k, z = (at - t) / 86400, self.zenith(at)
            return math.asin(max(-1, min(1, dot(c, z) * (1 - k) + dot(d, z) * k))) / RAD
        return sun

    def kp_at(self, at):
        h = (at + j2000_0 - self.kp[0]) // 10800 if self.kp else -1
        return self.kp[1][h] / 10 if 0 <= h < len(self.kp[1]) else 0

    def aurora_window(self, t, soon=50400):
        """Kp must be high enough to see the light above the horizon, from this distance to the pole."""
        need = max(2, (65.2 - self.magnetic) / 2.05)
        if not self.kp or max(self.kp[1]) / 10 < need:
            return None
        sun = self.dark(t)

        def seen(at):
            kp = self.kp_at(at)
            return kp if kp >= need and (self.cover(at) or 0) <= CLOUDS_MAX and sun(at) < -10 else 0
        w = self.scan(t, soon, seen)
        return w and w + (self.kp_at(w[2]), need)

    def meteor_window(self, t, soon=50400):
        near = None
        for at, kind, s in self.events(t + j2000_0 - 100000, 9):
            if kind == 2 and at - t - j2000_0 < 150000:
                near = at - j2000_0, SHOWERS[s[:4]]
        if not near:
            return None
        peak, (name, ra, dec, most, drop) = near
        v = math.cos(dec * RAD) * math.cos(ra * RAD), math.cos(dec * RAD) * math.sin(ra * RAD), math.sin(dec * RAD)
        sun, moon = self.dark(t), unit(MOON, t + 43200)
        lit = (1 - math.cos(moon_age(t + 43200) * RAD)) / 2

        def seen(at):
            """Meteors per hour under a town sky."""
            if (self.cover(at) or 0) > CLOUDS_MAX or sun(at) > -10:
                return 0
            z = self.zenith(at)
            up = dot(v, z)
            if up < 0.2:
                return 0
            faintest = 5.3 - (1.6 * lit if dot(moon, z) > 0 else 0)
            n = most * up * 2.3 ** (faintest - 6.5) * 10 ** (-drop * abs(at - peak) / 86400)
            return n if n >= 2 else 0
        w = self.scan(t, soon, seen)
        return w and w + (name, seen(w[2]), v)

    def window(self, p, t, soon=86400):
        """When a planet can be seen, clouds included: (from, until, best moment). None if that does not begin soon."""
        a, b, sun_at = unit(p, t), unit(p, t + 86400), self.dark(t)

        def seen(at):
            k, z = (at - t) / 86400, self.zenith(at)
            alt = math.asin(max(-1, min(1, dot(a, z) * (1 - k) + dot(b, z) * k))) / RAD
            sun = sun_at(at)
            return alt if alt > LOWEST and sun < -1 and alt - sun > TWILIGHT[p] and (self.cover(at) or 0) <= CLOUDS_MAX else 0
        return self.scan(t, soon, seen)

    def scan(self, t, soon, seen):
        """First period in which seen() gives a number: (from, until, moment with the highest number)."""
        def edge(dark, light):
            while abs(light - dark) > 40:
                m = (dark + light) // 2
                if seen(m):
                    light = m
                else:
                    dark = m
            return light
        start = best = None
        top = 0
        for at in range(t, t + 86401, 900):
            alt = seen(at)
            if start is None and at - t > soon:
                return None
            if alt and start is None:
                start = at if at == t else edge(at - 900, at)
            if not alt and start is not None:
                end = edge(at, at - 900)
                return start, end + 40, end if best is None or seen(end) > top else best
            if alt > top:
                top, best = alt, at
        return None if start is None else (start, t + 86400, best)

    def up_down(self, p, utc):
        t = j2000(utc)
        return [None if at is None else at + j2000_0 for at in
                (crossing(p, t, self.lat, self.east, True), crossing(p, t, self.lat, self.east, False))]

    # ---- moon ----
    def moon_open(self, utc):
        self.load(0, 3600)
        t = j2000(utc)
        age = moon_age(t)
        nxt = min(self.events(utc, 1, "Full") + self.events(utc, 1, "New"))
        up, down = self.up_down(MOON, utc)
        alt, az = altitude(MOON, t, self.lat, self.east)
        if alt < 0 and up and down:                  # not up: as it will look halfway its trip
            t = j2000(up + ((down - up) % 89400) // 2)
        m, s, z = unit(MOON, t), unit(SUN, t), self.zenith(t)
        k = dot(z, m)
        u = [z[i] - k * m[i] for i in range(3)]
        k = math.sqrt(dot(u, u)) or 1
        u = [q / k for q in u]
        right = m[1] * u[2] - m[2] * u[1], m[2] * u[0] - m[0] * u[2], m[0] * u[1] - m[1] * u[0]
        sx, sy = dot(s, right), dot(s, u)
        k = math.sqrt(sx * sx + sy * sy) or 1
        pole = 0, -0.39777, 0.91748                  # of the ecliptic: the moon's own axis is within 2 degrees of it
        nx, ny = dot(pole, right), dot(pole, u)
        n = math.sqrt(nx * nx + ny * ny) or 1
        self.data = math.acos(max(-1, min(1, dot(s, m)))), sx / k, sy / k, int(256 * nx / n), int(256 * ny / n), phase_name(age), [
            "{}% lit".format(int((1 - math.cos(age * RAD)) * 50 + 0.5)),
            "now {} {}".format(compass(az), height(alt)) if alt > 0 else "not up now"] + self.times(up, down) + [
            "{} {}".format(nxt[2].split()[0], self.day(nxt[0]))]

    def shine(self, x, y, z):
        for i, q in enumerate((x, y, z)):
            self.hor[i] = int(256 * q) + 256
        return self.hor

    def moon_draw(self, ms):
        far, sx, sy, nx, ny, name, rows = self.data
        o = self.o
        a = far * (1 - (1 - min(1, ms / 1400)) ** 3)
        o.fill(0)
        for i in range(0, 360, 12):
            o.pixel(int(31.5 + 30 * math.cos(i * RAD)), int(32 + 30 * math.sin(i * RAD)), 1)
        draw_moon(self.buf, o.buffer, BAYER, 31, 32, self.shine(sx * math.sin(a), sy * math.sin(a), -math.cos(a)), nx, ny)
        for i, s in enumerate(name):
            o.text(s, 64, 1 + 9 * i)
        o.hline(65, 19, 62, 1)
        for i, s in enumerate(rows):
            if ms > 500 + 150 * i:
                self.text(s, 66, 22 + 8 * i + (i > 1) + (i > 3))

    # ---- one planet ----
    def planet_open(self, utc):
        others = [p for p in self.now_up if p != self.planet] or list(self.now_up)
        self.show_planet(random.choice(others), utc)

    def show_planet(self, p, utc):
        w = self.window(p, j2000(utc))
        if w is None:
            self.now_up.discard(p)
            raise ValueError(BODIES[p] + " not visible")
        self.planet = p
        self.load(1 + (p if p < 2 else p - 1))
        t = j2000(utc)
        lon, lat, dist = ecliptic(p, t)
        sun = ecliptic(SUN, t)
        r = math.sqrt(sum(q * q for q in helio(p, t)))
        c = max(-1, min(1, (r * r + dist * dist - sun[2] * sun[2]) / (2 * r * dist)))
        side = 1 if wrap(lon - sun[0]) > 0 else -1
        tilt = 0
        if p == SATURN:
            tilt = math.asin(math.sin(28.05 * RAD) * math.cos(lat * RAD) * math.sin((lon - 169.9) * RAD)
                             - math.cos(28.05 * RAD) * math.sin(lat * RAD))
        now = w[0] == t
        at = t if now else w[2]
        alt, az = altitude(p, at, self.lat, self.east)
        start, end, best = [self.clock(q + j2000_0) for q in w]
        rows = ["visible now", "until " + end] if now else [start + "-" + end, "best " + best]
        rows += ["look " + compass(az), "{}, {}*".format(height(alt), int(alt + 0.5))]
        if now:
            rows.append("best now" if w[2] - t < 900 else "best " + best)
        cloud = self.cover(at)
        if cloud is not None:
            rows.append("clouds {}%".format(cloud))
        if len(rows) < 6:
            rows.append(far(dist * AU_KM))
        self.data = side * math.sqrt(1 - c * c), c, tilt * (-1 if self.lat < 0 else 1), rows

    def planet_draw(self, ms):
        s, c, tilt, rows = self.data
        o = self.o
        o.fill(0)
        spin = 95 - ms // 150 % 96
        light, south = self.shine(s, 0, c), 1 if self.lat < 0 else 0
        if self.planet == SATURN:
            for half in (3, 12):
                front = (half == 12) == (tilt > 0)
                if front:
                    self.saturn(half, tilt)
            self.o.ellipse(31, 32, 14, 14, 0, True)
            draw_globe(self.buf, o.buffer, BAYER, 31, 32, spin, light, south)
            for half in (3, 12):
                if (half == 12) != (tilt > 0):
                    self.saturn(half, tilt)
        else:
            draw_globe(self.buf, o.buffer, BAYER, 30, 32, spin, light, south)
        for i, (x, y) in enumerate(((3, 6), (57, 9), (8, 57), (54, 60), (1, 38), (61, 45))):
            if (ms // 300 + i) % 7:
                o.pixel(x, y, 1)
        self.card(BODIES[self.planet], rows, ms)

    def saturn(self, half, tilt):
        k = abs(math.sin(tilt))
        for r in (18, 19, 20, 21, 22, 23, 26, 27, 28, 30):
            self.o.ellipse(31, 32, r, int(r * k + 0.5), 1, False, half)

    # ---- stars above the horizon ----
    def stars_open(self, utc):
        t = j2000(utc)
        dark = altitude(SUN, t, self.lat, self.east)[0] < -7
        if not dark:
            at = crossing(SUN, t, self.lat, self.east, False, -9)
            t = at or t
        view = memoryview(self.buf)
        with open("sky.bin", "rb") as f:
            f.seek(self.at[6])
            n, lines, cons = struct.unpack("<HHH", f.read(6))
            f.readinto(view[:8 * n])
            at = self.at[6] + 6 + 8 * n
            f.seek(at + 4 * lines)
            for i in range(cons):
                f.readinto(view[8 * n + 6 * i:8 * n + 6 * i + 6])
                f.seek(18, 1)
            f.seek(self.at[7])
            deep = f.read(1)[0]
            deep = [struct.unpack("<hhhB14s", f.read(21)) for _ in range(deep)]
        th, f = sidereal(t, self.east) * RAD, self.lat * RAD
        st, ct, sf, cf = math.sin(th), math.cos(th), math.sin(f), math.cos(f)
        frame = ((-st, ct, 0), (-sf * ct, -sf * st, cf), (cf * ct, cf * st, sf))     # east, north, up
        for i in range(3):
            self.hor[i] = int(frame[2][i] * 16384) + 16384
        deep = [((x / 16000, y / 16000, z / 16000), kind, name.rstrip(b"\0").decode()) for x, y, z, kind, name in deep]
        deep = [q for q in deep if dot(q[0], frame[2]) > 0.05]
        ring = []
        for i in range(0, 360, 6):
            c, w = math.sin(i * RAD), math.cos(i * RAD)
            ring.append([c * frame[0][j] + w * frame[1][j] for j in range(3)])
        seen = []
        for p in (MOON, 1, 4, 3, 5, 0, 6, 7):
            v = unit(p, t)
            if dot(v, frame[2]) > 0.03:
                seen.append((p, v))
        self.data = n, cons, deep, (at, lines), frame, seen, ("" if dark else "tonight ") + self.clock(t + j2000_0), unit(SUN, t), ring
        self.near_check = 0
        self.near, self.near_t, self.near_lines, self.near_name = -1, 0, (), ""

    def project(self, v):
        m = self.view
        d = 1 + v[0] * m[2][0] + v[1] * m[2][1] + v[2] * m[2][2]
        if d < 0.9:
            return None
        return (int(64.5 + 108 * (v[0] * m[0][0] + v[1] * m[0][1] + v[2] * m[0][2]) / d),
                int(32.5 - 108 * (v[0] * m[1][0] + v[1] * m[1][1] + v[2] * m[1][2]) / d))

    def star(self, i):
        return [q / 16000 for q in struct.unpack_from("<hhh", self.buf, 8 * i)]

    def stars_draw(self, ms):
        n, cons, deep, at, frame, seen, clock, sun, ring = self.data
        o = self.o
        k = min(ms, 19000) / 19000
        pan = 95 + k * 170 if self.lat >= 0 else 85 - k * 170        # along the side where the planets are
        tilt = (24 + 12 * math.sin(k * math.pi)) * RAD
        sa, ca, sh, ch = math.sin(pan * RAD), math.cos(pan * RAD), math.sin(tilt), math.cos(tilt)
        e, nn, u = frame
        self.view = [[ca * e[i] - sa * nn[i] for i in range(3)],
                     [-sh * (sa * e[i] + ca * nn[i]) + ch * u[i] for i in range(3)],
                     [ch * (sa * e[i] + ca * nn[i]) + sh * u[i] for i in range(3)]]
        for i in range(9):
            self.mat[i] = int(self.view[i // 3][i % 3] * 16384) + 16384
        o.fill(0)
        draw_stars(self.buf, min(n, n * ms // 900), self.mat, self.hor, o.buffer, ms // 120)
        if ms > 900:
            self.figure(ms, n, cons, at)
        label = 50, None
        for v, kind, name in deep:
            xy = self.project(v)
            if xy and 3 < xy[0] < 124 and 11 < xy[1] < 54:
                self.cloud(kind, *xy)
                if abs(xy[0] - 64) < label[0]:
                    label = abs(xy[0] - 64), name, xy
        shown = [(p, xy[0], xy[1]) for p, xy in ((p, self.project(v)) for p, v in seen) if xy and -8 < xy[0] < 136 and 12 < xy[1] < 54]
        for p, x, y in shown[::-1]:
            self.wanderer(p, x, y, sun)
        boxes = [(x - 5, y, 11) for _, x, y in shown]        # names stay clear of these
        for p, x, y in shown:
            self.tag(BODIES[p], x, y, 9 if p == MOON else 8, boxes)
        if label[1]:
            self.tag(label[1], label[2][0], label[2][1], 6, boxes)
        first = int(pan) // 6
        for i in range(first - 10, first + 12) if tilt < 0.6 else ():
            xy = self.project(ring[i % 60])
            if xy and 0 <= xy[0] < 128 and xy[1] < 64:
                o.pixel(xy[0], xy[1], 1)
        for i, w in enumerate(WINDS):
            if abs(wrap(45 * i - pan)) < 70:
                a = 45 * i * RAD
                v = [0.99 * (math.sin(a) * e[j] + math.cos(a) * nn[j]) + 0.14 * u[j] for j in range(3)]
                xy = self.project(v)
                if xy:
                    self.box(w, xy[0] - 5 * len(w) // 2, 56)
        self.box(clock, 1, 0)
        self.box(self.near_name, 127 - 5 * len(self.near_name), 0)

    def box(self, s, x, y):
        self.o.fill_rect(x - 1, y, 5 * len(s) + 1, 8, 0)
        self.text(s, x, y)

    def tag(self, name, x, y, gap, boxes):
        """Name next to an object, left out if it would cover another name."""
        w = 5 * len(name)
        for lx in (x + gap, x - gap - w):
            if 0 <= lx and lx + w <= 128 and not any(lx < b + d and b < lx + w and abs(y - c) < 9 for b, c, d in boxes):
                self.box(name, lx, y - 4)
                boxes.append((lx, y, w))
                return

    def cloud(self, kind, x, y):
        o = self.o
        self.disc(x, y, 3, 0)
        if kind == 0:                                  # galaxy: a tilted oval
            for dx, dy in ((-3, 1), (-2, 0), (-2, 1), (-1, 0), (0, 0), (1, 0), (2, -1), (2, 0), (3, -1), (0, -1), (0, 1)):
                o.pixel(x + dx, y + dy, 1)
        elif kind == 1:                                # cluster: a handful of stars
            for dx, dy in ((0, 0), (-2, -1), (2, 1), (1, -2), (-1, 2), (3, -1), (-3, 1)):
                o.pixel(x + dx, y + dy, 1)
        else:                                          # nebula: a haze
            for dx, dy in ((-3, 0), (-1, 0), (1, 0), (-2, -1), (0, -1), (2, -1), (4, -1), (1, -2), (3, -2), (-2, 1), (0, 1), (-1, 2)):
                o.pixel(x + dx, y + dy, 1)

    def closest(self, n, cons):
        best, near = 0.80, -1
        z, u = self.view[2], self.data[4][2]
        for i in range(cons):
            x, y, w = struct.unpack_from("<hhh", self.buf, 8 * n + 6 * i)
            d = (x * z[0] + y * z[1] + w * z[2]) / 16000
            if i < FAMOUS:
                d += 0.05
            if i == self.near:
                d += 0.03
            if d > best and (x * u[0] + y * u[1] + w * u[2]) > 1500:
                best, near = d, i
        return near

    def figure(self, ms, n, cons, at):
        """The constellation closest to the middle: its lines are drawn one by one."""
        near = self.near
        if ms >= self.near_check:
            self.near_check = ms + 600
            near = self.closest(n, cons)
        if near != self.near:
            self.near, self.near_t = near, ms
            if near >= 0:
                with open("sky.bin", "rb") as f:
                    f.seek(self.at[6] + 6 + 8 * n + 4 * (at[1]) + 24 * near + 6)
                    first, count, name = struct.unpack("<HH14s", f.read(18))
                    self.near_name = name.rstrip(b"\0").decode()
                    f.seek(at[0] + 4 * first)
                    self.near_lines = array("H", f.read(4 * count))
        if near < 0:
            self.near_name = ""
            return
        L = self.near_lines
        part = (ms - self.near_t) / 60
        for k in range(min(len(L) // 2, int(part) + 1)):
            a, b = self.project(self.star(L[2 * k])), self.project(self.star(L[2 * k + 1]))
            if not a or not b:
                continue
            f = min(1, part - k)
            self.o.line(a[0], a[1], int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), 1)

    def wanderer(self, p, x, y, sun):
        o = self.o
        if p == MOON:
            m = [v for q, v in self.data[5] if q == MOON][0]
            c = dot(sun, m)
            side = [sun[i] - c * m[i] for i in range(3)]
            sx, sy = dot(side, self.view[0]), dot(side, self.view[1])
            k = math.sqrt(max(0, 1 - c * c) / (sx * sx + sy * sy or 1))
            self.phase(x, y, 5, sx * k, sy * k, -c)
            return
        self.disc(x, y, 4, 0)
        self.disc(x, y, 2 if p in (1, 4, 5) else 1)
        if p == SATURN:
            o.hline(x - 4, y, 9, 1)

    def phase(self, x, y, r, sx, sy, sz):
        """Small moon, lit from the direction (right, up, towards us)."""
        self.disc(x, y, r + 1, 0)
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                q = r * r + r // 2 - dx * dx - dy * dy
                if q >= 0 and dx * sx - dy * sy + math.sqrt(q) * sz > 0:
                    self.o.pixel(x + dx, y + dy, 1)
        self.o.ellipse(x, y, r, r, 1)

    # ---- meteors and aurora, only when there are any ----
    def times_of(self, w, t):
        start, end, best = [self.clock(q + j2000_0) for q in w[:3]]
        return ["visible now", "until " + end] if w[0] <= t else [start + "-" + end, "best " + best]

    def meteors_open(self, utc):
        t = j2000(utc)
        w = self.meteors = self.meteor_window(t)
        if not w:
            raise ValueError("no meteors")
        name, n, v = w[3:]
        z = self.zenith(w[2])
        th = sidereal(w[2], self.east) * RAD
        north = v[2] * math.cos(self.lat * RAD) - (v[0] * math.cos(th) + v[1] * math.sin(th)) * math.sin(self.lat * RAD)
        az = math.atan2(v[1] * math.cos(th) - v[0] * math.sin(th), north) / RAD % 360
        cloud = self.cover(w[2])
        self.data = [name] + self.times_of(w, t) + ["{} an hour".format(int(n + 0.5)),
                     "overhead" if dot(v, z) > 0.94 else "from the " + compass(az)] + (
                     [] if cloud is None else ["clouds {}%".format(cloud)])

    def meteors_draw(self, ms):
        o = self.o
        o.fill(0)
        for i in range(26):
            if (ms // 250 + 5 * i) % 11:
                o.pixel((i * 37 + 5) % 61, (i * i * 7 + 11 * i) % 62, 1)
        for i in range(4):
            q = ms + 450 * i
            a = (q // 1800 * 7 + 5 * i) % 16 * 0.3927 + 0.2
            ca, sa = math.cos(a), math.sin(a)
            r = 6 + q % 1800 // 26
            for k in range(24):                      # a bright head, a tail that thins out
                d = r - k
                x, y = int(30.5 + d * ca), int(26.5 + d * sa)
                if d > 5 and 0 <= x < 61 and 0 <= y < 63 and (k < 14 or k % 2):
                    o.fill_rect(x, y, 2 if k < 7 else 1, 2 if k < 4 else 1, 1)
        self.card("Meteors", self.data, ms)

    def aurora_open(self, utc):
        t = j2000(utc)
        w = self.aurora = self.aurora_window(t)
        if not w:
            raise ValueError("no aurora")
        kp, need = w[3:]
        cloud = self.cover(w[2])
        self.data = self.times_of(w, t) + [
            "overhead" if kp > need + 2.5 else "look {}, low".format("N" if self.lat > 0 else "S"),
            "Kp {:.1f}".format(kp), "naked eye" if kp >= need + 1 else "with camera"] + (
            [] if cloud is None else ["clouds {}%".format(cloud)])
        self.shape = bytearray(180)

    def aurora_draw(self, ms):
        o = self.o
        o.fill(0)
        t = ms / 900
        for i in range(12):
            o.pixel((i * 23 + 7) % 60, (i * i * 5 + 3 * i) % 40, 1)
        for x in range(60):
            q = math.sin(x / 9 + t) + 0.6 * math.sin(x / 4.3 - 0.7 * t)
            self.shape[3 * x] = int(48 + 5 * q)
            self.shape[3 * x + 1] = int(32 + 9 * math.sin(x / 7 - t))
            self.shape[3 * x + 2] = int(46 + 20 * math.sin(x * 1.1 + 2 * q))
        draw_curtain(o.buffer, BAYER, self.shape)
        self.card("Aurora", self.data, ms)

    def card(self, title, rows, ms):
        self.o.fill_rect(62, 0, 66, 64, 0)
        self.o.text(title, 66, 1)
        self.o.hline(66, 10, 61, 1)
        for i, q in enumerate(rows):
            if ms > 300 + 150 * i:
                self.text(q, 66, 13 + 8 * i + (i > 1) + (i > 3))

    # ---- what is coming up ----
    def events_open(self, utc):
        L = self.events(utc - 43200, 4)
        lt = time.localtime(utc + self.offset(utc))
        today = time.mktime((lt[0], lt[1], lt[2], 0, 0, 0, 0, 0)) // 86400
        t, kind, s = L[0]
        days = (t + self.offset(t)) // 86400 - today
        when = "today" if days == 0 else "yesterday" if days < 0 else "tomorrow" if days == 1 else "in {} days".format(days)
        self.data = L, "{}, {}".format(when, self.clock(t) if 0 <= days < 2 else self.day(t))

    def events_draw(self, ms):
        L, when = self.data
        o = self.o
        o.fill(0)
        self.icon(L[0][1], L[0][2], 14, 15, ms)
        self.text(when, 32, 5)
        n = max(0, ms - 300) // 40
        self.text(L[0][2][:n], 32, 16)
        o.hline(32, 26, min(95, ms // 6), 1)
        for i, (t, k, s) in enumerate(L[1:]):
            if ms > 900 + 250 * i:
                y = 35 + 10 * i
                self.text(self.day(t), 0, y)
                self.text(s, 33, y)

    def icon(self, kind, s, x, y, ms):
        o = self.o
        if kind == 0:
            age = 180 if s[1] == "u" else 90 if s[0] == "F" else 270 if s[0] == "L" else 0
            light = age * RAD
            self.phase(x, y, 11, math.sin(light) * (1 if self.lat >= 0 else -1), 0, -math.cos(light))
        elif kind == 1:
            if s[0] == "S":
                self.disc(x, y, 10)
                self.disc(x + 7 - min(5, ms // 500), y - 2, 10, 0)
                o.ellipse(x, y, 10, 10, 1)
            else:
                o.ellipse(x, y, 11, 11, 1)
                for j in range(-10, 11):
                    for i in range(-10, 11):
                        if i * i + j * j < 100 and (i + 2 * j) % 4 == 0:
                            o.pixel(x + i, y + j, 1)
        elif kind == 2:
            for i in range(4):
                q = (ms // 40 + 17 * i) % 44
                mx, my = x + 14 + 5 * i - q, y - 20 + 4 * i + q
                for j in range(9):
                    if 0 <= mx + j < 29 and 0 <= my - j < 31 and (j < 5 or j % 2):
                        o.pixel(mx + j, my - j, 1)
                if 1 <= mx < 28 and 1 <= my < 30:
                    self.disc(mx, my, 1)
        elif kind == 3:
            self.disc(x, y, 6)
            for i in range(8):
                a = (i * 45 + ms // 60) * RAD
                o.line(int(x + 0.5 + 9 * math.cos(a)), int(y + 0.5 + 9 * math.sin(a)),
                       int(x + 0.5 + 12 * math.cos(a)), int(y + 0.5 + 12 * math.sin(a)), 1)
        elif kind == 4:
            self.disc(x - 4, y + 3, 6)
            if s[0] == "M" and s[1] == "o":
                self.disc(x - 1, y + 1, 5, 0)
            self.disc(x + 7, y - 6, 3 if ms // 400 % 4 else 2)
        else:
            o.ellipse(x, y, 13, 4, 1)
            self.disc(x, y, 8, 0)
            self.disc(x, y, 7)
            for r, c in ((3, 0), (4, 1), (5, 0)):
                o.ellipse(x, y, 13, r, c, False, 12)


SHOW_MS = 10000, 11000, 19500, 9000, 11000, 11000      # moon, planet, stars, events, meteors, aurora
