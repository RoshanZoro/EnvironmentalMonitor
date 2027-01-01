"""NL-Alert: finds the warnings for one place in the public feed, piece by piece because the list does not fit in memory."""
import json, math, time

URL = "https://api.public-warning.app/api/v1/providers/nl-alert/alerts"
MARGIN_KM = 1                # the location in config.py is rounded, so an alert this close counts too
MAX_TEXT = 900
ACCENTS = {"\u00e9": "e", "\u00e8": "e", "\u00ea": "e", "\u00eb": "e", "\u00ef": "i", "\u00ed": "i", "\u00f6": "o", "\u00f3": "o",
           "\u00fc": "u", "\u00fa": "u", "\u00e1": "a", "\u00e0": "a", "\u00e4": "a", "\u00e7": "c", "\u20ac": "EUR ",
           "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": "-"}


def unescape(raw):
    for cut in range(8):                     # a text that was too long can end halfway a character
        try:
            return json.loads('"' + bytes(raw[:len(raw) - cut]).decode() + '"')
        except ValueError:
            pass
    return "".join(chr(c) for c in raw if 32 <= c < 127)


def stamp(s):
    """"2026-12-30T00:23:13Z" -> seconds"""
    t = int(time.mktime((int(s[:4]), int(s[5:7]), int(s[8:10]), int(s[11:13]), int(s[14:16]), int(s[17:19]), 0, 0, 0)))
    if s[-6] in "+-" and s[-3] == ":":
        off = int(s[-5:-3]) * 3600 + int(s[-2:]) * 60
        t += off if s[-6] == "-" else -off
    return t


class Feed:
    def __init__(self, lat, lon):
        self.lat, self.lon = lat, lon
        self.kx = 111.3 * math.cos(math.radians(lat))
        self.depth = self.lists = 0
        self.text = self.item = self.first = self.prev = None
        self.esc = self.value = self.area = self.inside = self.ended = False
        self.key = self.last = ""

    def feed(self, data):
        """Returns the alerts that are complete."""
        out = []
        for c in data:
            s = self.text
            if s is not None:
                if c == 34 and not self.esc:
                    self.string_end()
                elif self.area and c == 32:
                    self.point()
                elif len(s) < MAX_TEXT:
                    s.append(c)
                self.esc = c == 92 and not self.esc
            elif c == 34:
                self.text, self.esc = bytearray(), False
                self.area = self.value and self.key == "area" and self.depth == 2
                self.first = self.prev = None
                self.inside = False
            elif c == 58:
                self.key, self.value = self.last, True
                if self.depth == 2 and self.key == "area":
                    self.item["area"] = True
            elif c == 44:
                if self.lists < 2:
                    self.value = False
            elif c == 91:
                self.lists += 1
            elif c == 93:
                self.lists -= 1
            elif c == 123:
                self.depth += 1
                self.value = False
                if self.depth == 2:
                    self.item = {"hit": False, "rings": 0, "bad": False}
            elif c == 125:
                if self.depth == 2:
                    out.append(self.item)
                    self.item = None
                self.depth -= 1
                self.ended = self.depth == 0
        return out

    def string_end(self):
        if self.area:
            self.point()
            if self.first:
                self.edge(self.prev, self.first)
                self.item["rings"] += 1
                if self.inside:
                    self.item["hit"] = True
        elif not self.value:
            self.last = unescape(self.text)
        elif self.depth == 2:
            self.item[self.key] = unescape(self.text)
        self.text = None

    def point(self):
        if not self.text:
            return
        try:
            lat, lon = bytes(self.text).decode().split(",")
            p = (float(lon) - self.lon) * self.kx, (float(lat) - self.lat) * 111.3
        except ValueError:
            self.item["bad"] = True
            return
        finally:
            self.text = bytearray()
        if self.first is None:
            self.first = p
        else:
            self.edge(self.prev, p)
        self.prev = p

    def edge(self, a, b):
        (x, y), dx, dy = a, b[0] - a[0], b[1] - a[1]
        if (y > 0) != (b[1] > 0) and x - y * dx / dy > 0:
            self.inside = not self.inside
        n = dx * dx + dy * dy
        t = max(0, min(1, -(x * dx + y * dy) / n)) if n else 0
        if (x + t * dx) ** 2 + (y + t * dy) ** 2 <= MARGIN_KM ** 2:
            self.item["hit"] = True


def judge(a, now):
    """What to do with an alert: only "alert" wakes people up. In doubt it is a real one."""
    start = stamp(a["start_at"])
    stop = a["stop"] = stamp(a["stop_at"]) if a.get("stop_at") else start + 14400
    if start < now - 2 * 86400 and stop < now:
        return "end"                         # newest first: everything after this is older
    if stop <= now:
        return "over"
    if start > now + 120:
        return "later"
    if not a["hit"] and (a["rings"] or a["bad"] or "area" not in a):
        if a["bad"] or not a["rings"]:
            raise ValueError("unreadable area")
        return "elsewhere"
    s = a.get("message", "").lower()[:200]
    if "dit bericht is een test" in s or "dit is een test" in s or "dit is een nl-alert test" in s:
        return "test"
    # "stay inside until it is safe again" is not an all-clear
    if 0 <= s.find("eindbericht") < 40 or 0 <= s.find("de situatie") < 40 and " is weer veilig" in s:
        return "safe again"
    return "alert"


def plain(s):
    return "".join(c if " " <= c <= "~" else ACCENTS.get(c, " ") for c in s)
