from array import array
from binascii import a2b_base64
from machine import Pin, I2C, SoftI2C, PWM, RTC, Timer
from time import sleep, sleep_ms, sleep_us, ticks_ms, ticks_diff, ticks_add
import deflate, errno, gc, io, json, uctypes, math, micropython, random, framebuf, select, socket, network, struct
import time as _t
import guard, nlalert
try:
    import ssl
except ImportError:
    import ussl as ssl
try:
    import rp2
except ImportError:
    rp2 = None
from scd4x import SCD4X
from ssd1306 import SSD1306_I2C
import bme280
from config import WIFI_NETWORKS, LAT, LON, TZ, RADAR_KM, FINNHUB_KEY

# ================= SETTINGS =================
WIFI_MIN_RSSI = -80              # weaker than this: only used if nothing better is in range
WIFI_RETRY_MS = 30000            # give up on a connection attempt after this long
WIFI_TXPOWER = 10                # radio power in dBm (lower = smaller current spikes), None = default
NEWS_URL = "https://feeds.nos.nl/nosnieuwsalgemeen"            # Dutch
# NEWS_URL = "https://feeds.bbci.co.uk/news/world/rss.xml"     # English

CO2_OK, CO2_HIGH, CO2_BAD = 800, 1200, 2000     # screen and LED only, never any sound
CO2_UNSAFE = 5000            # 8-hour workplace limit; the only level that sounds the alarm
CO2_CLEAR = 4500             # alarm ends below this
CO2_MIN, CO2_MAX = 300, 40000   # outside this the sensor is wrong: outdoor air is above 400
UNSAFE_SAMPLES = 3           # samples in a row (~15 s), so breathing on the sensor can't trigger it
STALL_MS, ERROR_MS = 8000, 20000   # no sample for 8 s -> restart sensor; 20 s -> show OFFLINE
W_SCD = 0.5                  # weight of SCD4x in temp/RH average (0 = BME280 only)
TREND_PPM = 25               # change over ~60 s that shows the arrow

RAIN_PCT = 50                # rain probability (%) that counts as "rain"
WX_EVERY_MS = 15 * 60 * 1000
NEWS_EVERY_MS = 10 * 60 * 1000
NEWS_COUNT = 3
VERSE_URL = "https://beta.ourmanna.com/api/v1/get?format=json&order=daily"      # Bible verse of the day
KP_URL = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json"     # aurora
KP_EVERY_MS = 30 * 60 * 1000
VERSE_EVERY_MS = 2 * 60 * 60 * 1000
RADAR_API = "https://api.rainviewer.com/public/weather-maps.json"
RADAR_EVERY_MS = 5 * 60 * 1000   # look for a new picture (there is one every 10 minutes)
RADAR_FRAMES = 3                 # pictures to keep, 10 minutes apart: enough to see where the rain is going
RADAR_FILE = "radar.tmp"
RADAR_PAST, RADAR_AHEAD = 20, 60 # minutes the radar page plays: real pictures, then the rain moved on
TICKER_EVERY_MS = 60 * 1000      # one symbol is refreshed per interval (whole list ~16 min)
TICKER_FAST_MS = 15 * 1000       # ...but faster until every symbol has a first price
TICKER_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=1d&interval=1d"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
# (display name, Yahoo symbol, Finnhub symbol or None), 4 rows per screen.
# With a key, Finnhub is tried first; a symbol it can't serve on the free plan falls back to Yahoo.
TICKER_PAGES = (
    ("FX & CRYPTO", (("EURUSD", "EURUSD=X", "OANDA:EUR_USD"), ("USDJPY", "JPY=X", "OANDA:USD_JPY"),
                     ("BTC", "BTC-USD", "BINANCE:BTCUSDT"), ("ETH", "ETH-USD", "BINANCE:ETHUSDT"))),
    ("STOCKS", (("AAPL", "AAPL", "AAPL"), ("MSFT", "MSFT", "MSFT"),
                ("NVDA", "NVDA", "NVDA"), ("GOOGL", "GOOGL", "GOOGL"))),
    ("STOCKS", (("AMZN", "AMZN", "AMZN"), ("TSLA", "TSLA", "TSLA"),
                ("META", "META", "META"), ("ASML", "ASML.AS", None))),
    ("COMMODITIES", (("WTI", "CL=F", "OANDA:WTICO_USD"), ("BRENT", "BZ=F", "OANDA:BCO_USD"),
                     ("GOLD", "GC=F", "OANDA:XAU_USD"), ("SILVER", "SI=F", "OANDA:XAG_USD"))),
)
GRAPH_STEP_MS = 90 * 1000        # one graph column per 90 s: 120 columns = 3 hours
SLIDE_MS = 350                   # page slide animation, 0 = off

NIGHT_START, NIGHT_END = 22, 7   # night mode from 22:00 to 07:00 (local time)
NIGHT_LED = 0.03                 # LED brightness at night (0-1)
NIGHT_OLED, DAY_OLED = 0, 255    # OLED contrast (0-255)
EVENING_OLED = 64                # at the start of the night, then down to NIGHT_OLED in an hour
DAY_LED = 1.0                    # LED brightness during the day (0-1)
ERR_LED = 1500                   # LED level while CO2 is offline (0-65535, very dim)

BUZZER_ENABLED = True            # piezo/speaker on GP20
BOOT_MELODY = True               # quiet little tune at startup
# For a piezo driven by PWM, loudness peaks at 50% duty (32768) - that's the setting where the
# pin actually toggles the most; near 0 or near 65535 it's mostly just sitting LOW or HIGH, so it's
# quiet either way. So "quieter" settings move duty AWAY from 32768, "louder" ones move TOWARD it.
BOOT_VOL = 2000                  # boot melody duty (quiet: far from 32768)
ACK_VOL = 12000                  # short click when the button snoozes the alarm
ALARM_VOL = 32768                # 50%, the loudest a PWM piezo gets
ALARM_EVERY_MS = 8000            # how often the alarm repeats
ALARM_BLIND_MS = 10 * 60 * 1000  # the alarm goes on this long if the sensor fails while it sounds
NL_ALERT = 50.7 < LAT < 53.7 and 3.2 < LON < 7.3     # siren for an NL-Alert at this location
NL_DAY_MS, NL_NIGHT_MS = 5 * 60 * 1000, 60 * 1000
NL_OFF_MS = 15 * 60 * 1000       # no working check for this long: say so on the screen
SIREN_VOL = 32768
SIREN_MS = 10 * 60 * 1000        # then only the text stays
SNOOZE_MS = 10 * 60 * 1000       # front button or BOOTSEL mutes the alarm for this long (no alarm: shows the radar)
BTN_POLL_MS = 150                # how often the BOOTSEL button is checked

USE_WIFI = True                  # set False to test whether Wi-Fi causes the stalls
ONLINE_FETCH = True              # False: stay connected but download nothing (stall test)
SOFT_PRESSURE = True             # CO2 pressure correction in software: ppm x 1013.25 / hPa (BME280)
NTP_EVERY_MS = 60 * 60 * 1000    # re-sync the clock every hour
STD_OFFSET = 3600                # standard time offset from UTC in seconds (NL = +1 h)
EU_DST = True                    # +1 h between last Sunday of March and last Sunday of October
STATUS_EVERY_MS = 60000          # console status summary interval
FESTIVE = True                   # holiday screens and snow (needs the NTP clock)
NEW_YEAR_MIN = 10                # minutes of fireworks after midnight on 1 January, also in night mode
NEW_YEAR_SOUND = True            # countdown beeps and 15 s of fireworks on the buzzer, once at midnight
FESTIVE_TEST = None              # preview a theme any day: "newyear2027" "xmas" "yule" "advent3" "epiphany" "palm"
                                 # "goodfri" "easter" "eggs" "ascension" "pentecost"

WARMUP, RUN, ERROR = 0, 1, 2
P_CO2, P_WX, P_RAIN, P_NEWS, P_FEST, P_TICK, P_GRAPH, P_RADAR, P_VERSE = 0, 1, 2, 3, 4, 5, 6, 7, 8
P_MOON, P_PLANET, P_STARS, P_EVENTS, P_METEORS, P_AURORA = 9, 10, 11, 12, 13, 14
SHOW_MS = {P_CO2: 25000, P_WX: 7000, P_RAIN: 6000, P_NEWS: 8000, P_FEST: 8000, P_TICK: 6000,
           P_GRAPH: 8000, P_RADAR: 14000, P_VERSE: 12000}
# After every CO2 page one other page is picked at random. Higher number = more often, 0 = never.
# A page that was not shown for a while gets a better chance, one that was just shown hardly any.
CHANCE = {P_WX: 12, P_RAIN: 25, P_GRAPH: 10, P_RADAR: 8, P_VERSE: 7, P_FEST: 20, P_NEWS: 9, P_TICK: 7,
          P_MOON: 8, P_PLANET: 14, P_STARS: 8, P_EVENTS: 7, P_METEORS: 14, P_AURORA: 25}
FEST_EVERY_MS = 60 * 60 * 1000       # holiday screen at most this often
RADAR_RAIN_CHANCE = 25       # radar while there is rain around
OLD_MS = 3 * 60 * 60 * 1000  # weather and prices older than this are not shown
JOB_MAX_MS = 90000           # a download that takes longer is stopped

WX_URL = ("https://api.open-meteo.com/v1/forecast?latitude={}&longitude={}"
          "&current=temperature_2m,weather_code,is_day"
          "&hourly=precipitation_probability,cloud_cover&daily=uv_index_max"
          "&timezone={}&forecast_days=2").format(LAT, LON, TZ)

# ================= HARDWARE =================
i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=100000)
i2c_oled = SoftI2C(scl=Pin(9), sda=Pin(8))
scd = SCD4X(i2c)
bme = None


class Screen(SSD1306_I2C):
    """Without a screen everything else, the alarm above all, still has to work."""
    def init_display(self):
        try:
            super().init_display()
        except OSError:
            pass


oled = Screen(128, 64, i2c_oled)

led = PWM(Pin(19))
led.freq(1000)
led.duty_u16(0)

buzzer = PWM(Pin(20))
buzzer.freq(2000)
buzzer.duty_u16(0)

snooze_btn = Pin(22, Pin.IN, Pin.PULL_UP)      # front button on the PCB, to GND

wlan = network.WLAN(network.STA_IF)

# ================= DIAGNOSTICS =================
boot = ticks_ms()
stats = {"samples": 0, "stalls": 0, "idle": 0, "restarts": 0, "scd_err": 0, "crc": 0,
         "bme_err": 0, "oled_err": 0, "weather_ok": 0, "weather_fail": 0,
         "news_ok": 0, "news_fail": 0, "clock_ok": 0, "clock_fail": 0, "ticker_ok": 0, "ticker_fail": 0,
         "radar_ok": 0, "radar_fail": 0, "verse_ok": 0, "verse_fail": 0,
         "aurora_ok": 0, "aurora_fail": 0, "nlalert_ok": 0, "nlalert_fail": 0}
t_fetch = t_bme = None                 # ticks of last fetch end / BME read
wifi_was = None
http_bytes = 0
t_oled_log = 0


# ---- clock (NTP -> RTC in UTC, local time = UTC + offset with EU daylight saving) ----
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
clock_set = False


def last_sunday(y, m):
    wd = _t.localtime(_t.mktime((y, m, 31, 1, 0, 0, 0, 0)))[6]      # weekday of the 31st
    return 31 - (wd + 1) % 7


_tz = (0, 0, 0)               # from, until, offset


def tz_offset(utc):
    global _tz
    if not EU_DST:
        return STD_OFFSET
    if not _tz[0] <= utc < _tz[1]:
        y = _t.localtime(utc)[0]
        start = _t.mktime((y, 3, last_sunday(y, 3), 1, 0, 0, 0, 0))      # 01:00 UTC
        end = _t.mktime((y, 10, last_sunday(y, 10), 1, 0, 0, 0, 0))
        hour = utc // 3600 * 3600
        _tz = hour, hour + 3600, STD_OFFSET + 3600 if start <= utc < end else STD_OFFSET
    return _tz[2]


_lt = (0, None)


def local_tuple():
    """(y, mo, d, h, mi, s, weekday, yday) in local time, or None until synced."""
    global _lt
    if not clock_set:
        return None
    u = int(_t.time())
    if u != _lt[0]:
        _lt = u, _t.localtime(u + tz_offset(u))
    return _lt[1]


def log(tag, *a):
    t = ticks_diff(ticks_ms(), boot) // 1000
    stamp = "{:02d}:{:02d}:{:02d}".format(t // 3600, t // 60 % 60, t % 60)
    lt = local_tuple()
    if lt:
        stamp += " {:02d}:{:02d}:{:02d}".format(lt[3], lt[4], lt[5])
    print("[{}] {:<6}".format(stamp, tag), *a)


def ago(t):
    return "never" if t is None else "{:.1f}s ago".format(ticks_diff(ticks_ms(), t) / 1000)


def rssi():
    try:
        return wlan.status("rssi")
    except Exception:
        return "?"


def probe_scd():
    """Is the SCD4x on the bus, and is it measuring or idle (reset)?"""
    out = []
    try:
        out.append("bus " + ("ok" if 0x62 in i2c.scan() else "0x62 MISSING"))
    except OSError as e:
        out.append("scan err {}".format(e))
    try:
        out.append("status 0x{:04x}".format(scd._read_words(0xE4B8, 1)[0]))
    except Exception as e:
        out.append("status err {}: {}".format(type(e).__name__, e))
    try:                                   # only answers while the sensor is IDLE
        scd._read_words(0x2313, 1)
        out.append("IDLE (not measuring)")
    except Exception:
        out.append("measuring (no answer to idle-only cmd)")
    return " | ".join(out)


def bootsel_pressed():
    """True if the Pico's onboard BOOTSEL button is held. Polled sparingly (see BTN_POLL_MS):
    on the Pico W this briefly pauses flash access on both cores while it checks."""
    if rp2 is None:
        return False
    try:
        return bool(rp2.bootsel_button())
    except Exception:
        return False


# ================= BUZZER (piezo/speaker on GP20) =================
def beep(freq, ms, vol):
    if not BUZZER_ENABLED:
        return
    buzzer.freq(freq)
    buzzer.duty_u16(vol)
    sleep_ms(ms)
    buzzer.duty_u16(0)


def play(notes, vol):
    """notes: list of (freq, ms); freq 0 = rest."""
    if not BUZZER_ENABLED:
        return
    for f, ms in notes:
        if f:
            buzzer.freq(f)
            buzzer.duty_u16(vol)
        else:
            buzzer.duty_u16(0)
        sleep_ms(ms)
    buzzer.duty_u16(0)


BOOT_TUNE = ((523, 90), (0, 15), (659, 90), (0, 15), (784, 90), (0, 15), (1047, 150))   # C E G C, quiet


def boot_melody():
    play(BOOT_TUNE, BOOT_VOL)


def ack_beep():
    beep(600, 45, ACK_VOL)


boom = boom_t = None         # New Year's sound: (launch times, pitch, level, DMA channels), start time
BOOM_MS = 17500


def boom_load():
    global boom
    if rp2 is None:
        return
    boom = ()
    gc.collect()
    try:
        with open("sound.bin", "rb") as f:
            k, n = struct.unpack("<HH", f.read(4))
            launch = struct.unpack("<%dH" % k, f.read(2 * k))
            pitch, level = bytearray(2 * n), bytearray(2 * n)
            f.readinto(pitch)
            f.readinto(level)
    except (OSError, MemoryError) as e:
        log("BUZZER", "no New Year's sound:", e)
        return
    boom = launch, pitch, level, []
    log("BUZZER", "New Year's sound ready, free", gc.mem_free())


def boom_start(now):
    """The PWM hardware plays the tables: slices 6 and 7 tick 400 times a second, DMA then sets pitch and level."""
    global boom_t
    from machine import mem32
    launch, pitch, level, dma = boom
    buzzer.duty_u16(0)
    mem32[0x4005002C] = 64 << 4
    for i, (table, reg) in enumerate(((pitch, 0x40050038), (level, 0x40050034))):
        s = 0x40050078 + 20 * i
        mem32[s], mem32[s + 4], mem32[s + 8], mem32[s + 16] = 0, 16 << 4, 0, 125000000 // 16 // 400 - 1
        d = rp2.DMA()
        dma.append(d)
        d.config(read=table, write=reg, count=len(table) // 2, trigger=True,
                 ctrl=d.pack_ctrl(size=1, inc_write=False, treq_sel=30 + i, chain_to=d.channel))
    mem32[0x400500A0] |= 0xC0
    boom_t = now
    log("BUZZER", "New Year's sound")


def boom_stop():
    global boom, boom_t
    if boom_t is None:
        return
    from machine import mem32
    mem32[0x40050078] = mem32[0x4005008C] = 0
    for d in boom[3]:
        d.active(0)
        d.close()
    boom = boom_t = None
    buzzer.freq(2000)
    buzzer.duty_u16(0)


def alarm_sound():
    boom_stop()
    play(((3200, 100), (0, 40)) * 6, ALARM_VOL)


alerts = []              # NL-Alerts on the screen: (id, lines, end)
alert_t = nl_ok_t = ticks_ms()
siren = None
siren_f, siren_d = 2200, 40
SEEN_FILE = "nlalert.txt"
try:
    with open(SEEN_FILE) as f:
        alerts_seen = f.read().split("\n")
except OSError:
    alerts_seen = []


def siren_tick(_):
    global siren_f, siren_d
    siren_f += siren_d
    if not 2200 < siren_f < 3600:
        siren_d = -siren_d
    buzzer.freq(siren_f)


def siren_start():
    """On its own timer, so a download can't interrupt it."""
    global siren, siren_f, siren_d
    boom_stop()
    if siren is None:
        siren_f, siren_d = 2200, 40
        if BUZZER_ENABLED:
            buzzer.duty_u16(SIREN_VOL)
        siren = Timer(period=20, callback=siren_tick, hard=True)


def siren_stop():
    """Only now the alerts count as seen: after a restart halfway the siren has to come back."""
    global siren
    siren.deinit()
    siren = None
    buzzer.duty_u16(0)
    buzzer.freq(2000)
    alerts_seen.extend(a[0] for a in alerts if a[0] not in alerts_seen)
    del alerts_seen[:-10]
    try:
        with open(SEEN_FILE, "w") as f:
            f.write("\n".join(alerts_seen))
    except OSError as e:
        log("ALERT", "could not save:", e)


def alert_add(a, place):
    global alert_t
    key = a.get("id") or a["start_at"]
    if key in alerts_seen or key in [x[0] for x in alerts]:
        return 0
    text = nlalert.plain(a.get("message", "")) or "No text. Check the news."
    log("ALERT", text)
    alerts.insert(place, (key, wrap(text, 16, 99), a["stop"]))
    del alerts[3:]
    alert_t = ticks_ms()
    siren_start()
    return 1


def alert_tick(now):
    if siren and ticks_diff(now, alert_t) > SIREN_MS:
        siren_stop()
    if alerts and not siren and alerts[0][2] < _t.time():
        alerts.pop(0)


def alert_button():
    global alert_t
    if siren:
        siren_stop()
        ack_beep()
    else:
        alerts.pop(0)
    alert_t = ticks_ms()


def nl_off(now):
    return NL_ALERT and USE_WIFI and ticks_diff(now, nl_ok_t) > NL_OFF_MS


unsafe_n = 0
alarm_on = False
alarm_t = 0
snooze_t = None


def alarm_update(ppm):
    """Call once per CO2 sample."""
    global unsafe_n, alarm_on, alarm_t, snooze_t
    unsafe_n = unsafe_n + 1 if ppm >= CO2_UNSAFE else 0
    if not alarm_on and unsafe_n >= UNSAFE_SAMPLES:
        alarm_on, snooze_t = True, None
        alarm_t = ticks_add(ticks_ms(), -ALARM_EVERY_MS)
        log("BUZZER", "ALARM: CO2 {} ppm".format(ppm))
    elif alarm_on and ppm < CO2_CLEAR:
        alarm_on = False
        log("BUZZER", "alarm over, CO2 {} ppm".format(ppm))


def alarm_tick(now, age):
    """Keeps the alarm going, also when the sensor stops answering."""
    global alarm_on, alarm_t, snooze_t
    if not alarm_on:
        return
    if age > ALARM_BLIND_MS:
        alarm_on = False
        log("BUZZER", "alarm stopped, no readings for {} min".format(age // 60000))
        return
    if snooze_t is not None:
        if ticks_diff(now, snooze_t) < SNOOZE_MS:
            return
        snooze_t = None
    if siren is None and ticks_diff(now, alarm_t) >= ALARM_EVERY_MS:
        alarm_t = now
        alarm_sound()


def alarm_snooze(now):
    global snooze_t
    if alarm_on and snooze_t is None:
        snooze_t = now
        log("BUZZER", "alarm snoozed for {} min".format(SNOOZE_MS // 60000))
        ack_beep()


# ================= SENSOR HELPERS =================
def num(s):
    if isinstance(s, str):
        s = "".join(c for c in s if c in "0123456789.-")
    return float(s)


def read_bme():
    global bme
    try:
        if bme is None:
            bme = bme280.BME280(i2c=i2c, address=0x76)
        t, p, h = [num(v) for v in bme.values]
        if not 760 <= p <= 1100:                 # a sensor that just got power back sends nonsense first
            raise OSError("pressure {}".format(p))
    except (OSError, RuntimeError) as e:
        bme = None                               # set it up again next time, it may have lost power
        raise OSError(str(e))
    return t, p, h


def bus_clear():
    """A sensor that lost power halfway an answer can keep the data line low: clock the rest of that answer out."""
    global i2c
    scl, sda = Pin(1, Pin.OPEN_DRAIN, value=1), Pin(0, Pin.OPEN_DRAIN, value=1)
    for _ in range(9):
        scl(0)
        sleep_us(5)
        scl(1)
        sleep_us(5)
    sda(0)
    sleep_us(5)
    sda(1)
    i2c = scd.i2c = I2C(0, scl=Pin(1), sda=Pin(0), freq=100000)


def restart(idle=False):
    global scd_skip
    stats["restarts"] += 1
    scd_skip = 1                             # the first reading after a start is not reliable
    log("SCD4x", "restart #{}{}".format(stats["restarts"], " (was idle, start only)" if idle else ""))
    if not idle:
        try:
            scd.stop_periodic_measurement()
        except OSError as e:
            log("SCD4x", "stop failed:", e)
        sleep_ms(500)
    try:
        scd.start_periodic_measurement()
    except OSError as e:
        log("SCD4x", "start FAILED:", e)


scd_skip = 0
contrast = None
oled_bad = False


def oled_brightness(level, dim):
    # contrast alone stays fairly bright at 0; short pre-charge and low VCOMH dim the panel further
    for c in (0x81, level, 0xD9, 0x11 if dim else 0xF1, 0xDB, 0x00 if dim else 0x30):
        oled.write_cmd(c)


def oled_refresh():
    """A screen that lost its power for a moment answers again, but stays dark until it is set up."""
    global contrast
    oled.setup()
    oled.invert(inverted)
    contrast = None


def safe(fn, *a):
    global t_oled_log, oled_bad
    try:
        fn(*a)
    except Exception as e:
        stats["oled_err"] += 1
        if ticks_diff(ticks_ms(), t_oled_log) > 5000:
            t_oled_log = ticks_ms()
            log("OLED", "error {}: {}".format(type(e).__name__, e))
        if isinstance(e, OSError):
            oled_bad = True


# ================= ONLINE DATA =================
NETS = [n for n in WIFI_NETWORKS if n[0]]
wifi_idx = -1             # network currently tried / connected
wifi_skip = {}            # network index -> ticks until which it is skipped after a failed attempt
wifi_attempt = False      # connect() issued and not successful yet
wifi_try = 0


def wifi_pick():
    """Pick the first listed network with a usable signal, skipping ones that just failed."""
    global wifi_idx
    now = ticks_ms()
    ok = [i for i in range(len(NETS)) if ticks_diff(wifi_skip.get(i, now), now) <= 0]
    if not ok:
        wifi_skip.clear()
        ok = list(range(len(NETS)))
    if len(ok) == 1:
        wifi_idx = ok[0]
        return
    seen = {}
    try:
        for r in wlan.scan():                              # blocks ~2 s, only on (re)connect
            name = r[0].decode() if isinstance(r[0], bytes) else r[0]
            if r[3] > seen.get(name, -200):
                seen[name] = r[3]
    except Exception as e:
        log("WIFI", "scan failed:", e)
    usable = [i for i in ok if seen.get(NETS[i][0], -200) >= WIFI_MIN_RSSI]
    best = usable[0] if usable else None
    if best is None:
        for i in ok:
            n = NETS[i][0]
            if n in seen and (best is None or seen[n] > seen[NETS[best][0]]):
                best = i
    if best is None:                                       # none visible (hidden?): try the next one
        later = [i for i in ok if i > wifi_idx]
        best = later[0] if later else ok[0]
    wifi_idx = best
    known = ["{} {}".format(NETS[i][0], seen[NETS[i][0]]) for i in ok if NETS[i][0] in seen]
    log("WIFI", "in range:", ", ".join(known) if known else "none of the known networks",
        "-> choosing", NETS[best][0])


def wifi_connect():
    global wifi_attempt, wifi_try
    wifi_pick()
    name, pw = NETS[wifi_idx]
    log("WIFI", "connecting to", name)
    try:
        if pw:
            wlan.connect(name, pw)
        else:
            wlan.connect(name)
    except OSError as e:
        log("WIFI", "connect error:", e)
    wifi_attempt = True
    wifi_try = ticks_ms()


net_fails = 0             # downloads in a row that got no connection


def wifi_start():
    wlan.active(True)
    if WIFI_TXPOWER:
        try:
            wlan.config(txpower=WIFI_TXPOWER)
            log("WIFI", "TX power limited to", WIFI_TXPOWER, "dBm")
        except Exception as e:
            log("WIFI", "could not set TX power:", e)


def wifi_repair():
    """Connected, but nothing gets through: connect again, every third time with the radio switched off and on."""
    log("WIFI", net_fails, "downloads failed, connecting again")
    try:
        wlan.disconnect()
        if net_fails % 18 == 0:
            wlan.deinit()
            sleep_ms(500)
            wifi_start()
    except OSError as e:
        log("WIFI", "repair:", e)
    wifi_connect()


wx = None        # weather dict, filled by fetch_weather()
news = []        # list of headline strings


class HTTPError(ValueError):
    """HTTP status other than 200; the status code is e.args[0]."""


# Everything below is a generator: it yields whenever it has to wait, so the screen keeps moving during downloads.
def net_wait(t0):
    if ticks_diff(ticks_ms(), t0) > 8000:
        raise OSError("timeout")


dns_known = {}            # host -> (address, ticks)


def udp_ask(ip, port, msg, check):
    """Send a question and wait for an answer that check() accepts, None if there is none."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setblocking(False)
        p = select.poll()
        p.register(s, select.POLLIN)
        s.sendto(msg, net_address(ip, port))
        t0 = ticks_ms()
        while ticks_diff(ticks_ms(), t0) < 2000:
            if p.poll(0):
                d = check(s.recv(512))
                if d:
                    return d
            yield
    finally:
        s.close()


def net_address(ip, port):
    return socket.getaddrinfo(ip, port)[0][-1]         # a number, so this does not wait for the network


def dns_answer(d, key):
    """First IPv4 address in a DNS answer."""
    if len(d) < 12 or d[:2] != key or not d[2] & 128 or d[3] & 15:
        return None

    def skip(i):
        while d[i]:
            if d[i] >= 192:
                return i + 2
            i += d[i] + 1
        return i + 1
    try:
        i = 12
        for _ in range(d[4] << 8 | d[5]):
            i = skip(i) + 4
        for _ in range(d[6] << 8 | d[7]):
            i = skip(i)
            kind, n = d[i + 1], d[i + 8] << 8 | d[i + 9]
            i += 10
            if kind == 1 and n == 4:
                return "{}.{}.{}.{}".format(*d[i:i + 4])
            i += n
    except IndexError:
        pass


def lookup(host):
    """Address of a server. The built-in lookup stops the whole program while it waits, without a limit."""
    old = dns_known.get(host)
    if old and 0 <= ticks_diff(ticks_ms(), old[1]) < 3600000:
        return old[0]
    net = wlan.ifconfig()
    servers = [x for x in (net[3], net[2]) if x != "0.0.0.0"]
    for i in range(4):
        key = bytes((random.getrandbits(8), random.getrandbits(8)))
        q = key + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00"
        for part in host.split("."):
            q += bytes((len(part),)) + part.encode()
        ip = yield from udp_ask(servers[i // 2 % len(servers)], 53, q + b"\x00\x00\x01\x00\x01", lambda d: dns_answer(d, key))
        if ip:
            dns_known[host] = ip, ticks_ms()
            return ip
    if old:
        return old[0]
    raise OSError("no address for " + host)


def http_open(url, ua="pico", extra=""):
    """Send an HTTPS GET and return the stream. Uses HTTP/1.0 so servers don't send chunked data."""
    global radar_unzip
    _, _, host, path = url.split("/", 3)
    radar_unzip = None                       # the encryption can use that memory
    gc.collect()
    guard.step("address lookup", job_name)
    s = socket.socket()
    try:
        addr = net_address((yield from lookup(host)), 443)
        yield
        s.setblocking(False)
        try:
            s.connect(addr)
        except OSError as e:
            if e.errno != errno.EINPROGRESS:
                raise
        p = select.poll()
        p.register(s, select.POLLOUT)
        t0 = ticks_ms()
        while not p.poll(0):
            net_wait(t0)
            yield
        guard.step("encryption", job_name)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.verify_mode = ssl.CERT_NONE
        s = ctx.wrap_socket(s, server_hostname=host, do_handshake_on_connect=False)
        yield
        req = "GET /{} HTTP/1.0\r\nHost: {}\r\nUser-Agent: {}\r\nAccept: */*\r\n{}Connection: close\r\n\r\n"
        req = req.format(path, host, ua, extra).encode()
        t0 = ticks_ms()
        while req:
            gc.threshold(-1)                 # cleaning up during the encryption would double the time
            n = s.write(req)
            gc.threshold(8192)
            req = req[n or 0:]
            net_wait(t0)
            yield
    except BaseException:                    # also when the download is stopped halfway
        gc.threshold(8192)
        s.close()
        dns_known.pop(host, None)
        raise
    return s


def net_read(s, n):
    """Up to n bytes, b"" at the end."""
    t0 = ticks_ms()
    while True:
        d = s.read(n)
        if d is not None:
            return d
        net_wait(t0)
        yield


def net_exact(s, n):
    d = b""
    while len(d) < n:
        part = yield from net_read(s, n - len(d))
        if not part:
            raise ValueError("image cut off")
        d += part
    return d


def http_get(url, max_bytes=8000, ua="pico", extra=""):
    global http_bytes
    s = yield from http_open(url, ua, extra)
    try:
        data = b""
        try:
            while len(data) < max_bytes:
                chunk = yield from net_read(s, 1024)
                if not chunk:
                    break
                data += chunk
                yield
        except OSError:
            if not data:
                raise
    finally:
        s.close()
        s = None
        gc.collect()                         # else what is made next lands in the middle of the freed memory
    head, _, body = data.partition(b"\r\n\r\n")
    try:
        code = int(head[9:12].decode())
    except Exception:
        raise ValueError("bad response " + str(head[:20]))
    if code != 200:
        raise HTTPError(code)
    http_bytes = len(body)
    return body


def fetch_png(url, limit):
    """Save the compressed pixels of a 256x256 RGBA PNG. In a file, because memory has no room for them."""
    global http_bytes
    s = yield from http_open(url)
    try:
        head = bytearray()
        while head[-4:] != b"\r\n\r\n":
            head.extend((yield from net_exact(s, 1)))
            if len(head) % 32 == 0:
                yield
            if len(head) > 3000:
                raise ValueError("bad response")
        head = bytes(head)
        code = int(head[9:12].decode())
        if code != 200:
            raise HTTPError(code)
        size = 0
        for h in head.decode().lower().split("\r\n"):
            if h.startswith("content-length:"):
                size = int(h[15:].strip())
        if not 0 < size <= limit:
            raise ValueError("size {}".format(size))
        http_bytes = size
        h = yield from net_exact(s, 33)
        if h[16:26] != b"\x00\x00\x01\x00\x00\x00\x01\x00\x08\x06":
            raise ValueError("unexpected image format")
        with open(RADAR_FILE, "wb") as out:
            while True:
                h = yield from net_exact(s, 8)
                if h[4:] == b"IEND":
                    return
                n = int.from_bytes(h[:4], "big")
                while n:
                    part = yield from net_exact(s, min(n, 1024))
                    if h[4:] == b"IDAT":
                        out.write(part)
                    n -= len(part)
                    yield
                yield from net_exact(s, 4)
    finally:
        s.close()
        s = None
        gc.collect()                         # else what is made next lands in the middle of the freed memory


def fetch_weather():
    global wx
    d = json.loads((yield from http_get(WX_URL, 6000)))
    cur = d["current"]
    tm = cur["time"]                                   # "2026-09-19T14:15"
    h, m = int(tm[11:13]), int(tm[14:16])
    probs = [p or 0 for p in d["hourly"]["precipitation_probability"]][:24]

    rain = None
    start = None
    for i in range(h, len(probs)):
        if probs[i] >= RAIN_PCT:
            start = i
            break
    if start is not None:
        end, peak = len(probs), 0
        for i in range(start, len(probs)):
            if probs[i] < RAIN_PCT:
                end = i
                break
            peak = max(peak, probs[i])
        rain = {"start": start, "end": end, "peak": peak}

    uv = d["daily"]["uv_index_max"][0] or 0
    wx = {
        "temp": float(cur["temperature_2m"]),
        "code": int(cur["weather_code"]),
        "night": not cur.get("is_day", 1),
        "uv": int(round(uv)),
        "pmax": max(probs[h:] or [0]),
        "rain": rain,
        "min0": h * 60 + m,
        "date": tm[:10],
        "t0": ticks_ms(),
    }
    if sky:
        midnight0 = _t.mktime((int(tm[:4]), int(tm[5:7]), int(tm[8:10]), 0, 0, 0, 0, 0)) - d["utc_offset_seconds"]
        sky.clouds = int(midnight0), bytes(int(c or 0) for c in d["hourly"]["cloud_cover"])
    r_txt = ("{:02d}:00-{:02d}:00 {}%".format(rain["start"], rain["end"] % 24, rain["peak"])
             if rain else "none")
    return "{}C code {} UV {} rain {}".format(wx["temp"], wx["code"], wx["uv"], r_txt)


def fetch_news():
    global news
    body = yield from http_get(NEWS_URL, 7000)
    s = bytes(b for b in body if b < 128).decode()     # OLED font is ASCII only
    out = []
    i = s.find("<item")
    while i >= 0 and len(out) < NEWS_COUNT:
        a = s.find("<title>", i)
        b = s.find("</title>", a) if a >= 0 else -1
        if a < 0 or b < 0:
            break
        t = s[a + 7:b].replace("<![CDATA[", "").replace("]]>", "")
        while True:                                    # numeric entities -> apostrophe
            j = t.find("&#")
            k = t.find(";", j) if j >= 0 else -1
            if k < 0:
                break
            t = t[:j] + "'" + t[k + 1:]
        for ent, ch in (("&quot;", '"'), ("&apos;", "'"), ("&lt;", "<"),
                        ("&gt;", ">"), ("&amp;", "&")):
            t = t.replace(ent, ch)
        t = " ".join(t.split())
        if t:
            out.append(t)
        i = s.find("<item", b)
    if not out:
        raise ValueError("no headlines parsed from {} bytes".format(len(s)))
    news = out
    return "{} headlines, first: {}".format(len(out), out[0][:40])


verse = None                               # (reference, pages), see verse_layout
VERSE_GLYPHS, VERSE_FRAME = 329, 329 + 2 * 2280           # places in verse.bin
try:
    with open("verse.bin", "rb") as f:     # made by verse_art.py
        verse_art = f.read(326) if f.read(3) == b"VA3" else None
except OSError:
    verse_art = None


def verse_width(s, bold=0):
    return sum(verse_art[95 * bold + ord(c) - 32] for c in s)


def verse_layout(text):
    """Split into pages of up to 4 lines, all about equally full. Grapes hang next to the first line, so it is shorter."""
    best = None
    for rows in (4, 3, 2, 1):
        pages, page, cur = [], [], ""
        for w in text.split():
            t = cur + " " + w if cur else w
            if cur and verse_width(t) > (92 if page else 70):
                page.append(cur)
                t = w
                if len(page) == rows:
                    pages.append(page)
                    page = []
            cur = t
        pages.append(page + [cur])
        if best and len(pages) > len(best):
            break
        best = pages
    return best[:6]


def fetch_verse():
    global verse
    d = json.loads((yield from http_get(VERSE_URL, 3000)))["verse"]["details"]
    text = d["text"]
    for a, b in (("\u2018", "'"), ("\u2019", "'"), ("\u201c", '"'), ("\u201d", '"'), ("\u2013", "-"), ("\u2014", "-"), ("\u2026", "...")):
        text = text.replace(a, b)
    text = "".join(c if " " <= c <= "~" else " " for c in text)
    if not text.strip():
        raise ValueError("no verse")
    ref = "".join(c if " " <= c <= "~" else "-" for c in d["reference"])
    verse = (ref, verse_layout(text))
    return "{}, {} pages".format(verse[0], len(verse[1]))


def fetch_aurora():
    """Strength of the magnetic storm per 3 hours. The list starts a week ago: only keep what is still to come."""
    global http_bytes
    s = yield from http_open(KP_URL)
    now, first, kp, buf, http_bytes = int(_t.time()), None, bytearray(), b"", 0
    try:
        while True:
            d = yield from net_read(s, 512)
            if not d:
                break
            if not http_bytes and d[9:12] != b"200":
                raise HTTPError(str(d[9:12]))
            http_bytes += len(d)
            buf += d
            while True:
                a = buf.find(b'"time_tag":"')
                b = buf.find(b"}", a)
                if a < 0 or b < 0:
                    break
                q = buf[a + 12:b].decode()
                buf = buf[b + 1:]
                t = int(_t.mktime((int(q[:4]), int(q[5:7]), int(q[8:10]), int(q[11:13]), 0, 0, 0, 0)))
                if t + 10800 > now:
                    k = q.index('"kp":') + 5
                    first = first or t
                    kp.append(int(float(q[k:q.index(",", k)]) * 10 + 0.5))
            yield
    finally:
        s.close()
        s = None
        gc.collect()
    if not kp:
        raise ValueError("no forecast")
    sky.kp = first, bytes(kp)
    return "{} periods, now Kp {}, highest {}".format(len(kp), kp[0] / 10, max(kp) / 10)


def fetch_alerts():
    global http_bytes, nl_ok_t
    feed, head, http_bytes = nlalert.Feed(LAT, LON), b"", 0
    now, count, new, bad, end = int(_t.time()), 0, 0, None, False
    s = yield from http_open(nlalert.URL)
    try:
        while not end:
            d = yield from net_read(s, 512)
            if not d:
                break
            if head is not None:
                head += d
                i = head.find(b"\r\n\r\n")
                if i < 0:
                    if len(head) > 3000:
                        raise ValueError("bad response")
                    continue
                if head[9:12] != b"200":
                    raise HTTPError(head[9:12].decode())
                d, head = head[i + 4:], None
            http_bytes += len(d)
            for i in range(0, len(d), 64):
                for a in feed.feed(d[i:i + 64]):
                    count += 1
                    try:
                        kind = nlalert.judge(a, now)
                    except (ValueError, KeyError, IndexError) as e:
                        bad = e
                        continue
                    if kind == "alert":
                        new += alert_add(a, new)
                    end = end or kind == "end"
                yield
    finally:
        s.close()
        s = None
        gc.collect()
    if bad or not (end or feed.ended):
        raise ValueError(bad or "list cut off")
    nl_ok_t = ticks_ms()
    return "{} checked, {} new".format(count, new)


quotes_t = 0
quotes = {}                                # Yahoo symbol -> (price, % change vs previous close)
TICKER_FLAT = [(n, y, f) for _, rows in TICKER_PAGES for n, y, f in rows]
tick_i = 0
fh_bad = set()          # symbols Finnhub could not serve -> use Yahoo for them
fh_off = False          # True if Finnhub rejected every key


def jnum(s, key):
    """Number after "key": in a JSON string (works on truncated responses)."""
    i = s.find('"' + key + '":')
    if i < 0:
        raise ValueError("no " + key)
    i += len(key) + 3
    j = i
    while j < len(s) and s[j] in "0123456789.-eE+":
        j += 1
    return float(s[i:j])


def fmt_price(p):
    if p >= 100000:
        return "{:.0f}k".format(p / 1000)
    if p >= 1000:
        return "{:.0f}".format(p)
    if p >= 100:
        return "{:.1f}".format(p)
    if p >= 10:
        return "{:.2f}".format(p)
    return "{:.3f}".format(p)


def fmt_pct(v):
    a = abs(v)
    return ("+" if v >= 0 else "-") + ("{:.1f}".format(a) if a < 10 else "{:.0f}".format(a))


def fetch_finnhub(fsym):
    body = yield from http_get("https://finnhub.io/api/v1/quote?symbol=" + fsym, 2500, UA,
                    "X-Finnhub-Token: " + FINNHUB_KEY + "\r\n")
    s = bytes(b for b in body if b < 128).decode()
    p = jnum(s, "c")
    prev = jnum(s, "pc")
    if not p or not prev:
        raise ValueError("no data (c=0)")            # Finnhub answers zeros for unsupported symbols
    return p, (p - prev) / prev * 100


def fetch_yahoo(sym):
    body = yield from http_get(TICKER_URL.format(sym.replace("^", "%5E")), 4500, UA)
    s = bytes(b for b in body if b < 128).decode()
    p = jnum(s, "regularMarketPrice")
    prev = jnum(s, "chartPreviousClose")
    return p, (p - prev) / prev * 100 if prev else 0


def fetch_ticker():
    """Refresh ONE symbol per call (round robin) so each request stays small."""
    global tick_i, fh_off, quotes_t
    name, ysym, fsym = TICKER_FLAT[tick_i % len(TICKER_FLAT)]
    tick_i += 1
    src = "YH"
    if FINNHUB_KEY and not fh_off and fsym and ysym not in fh_bad:
        try:
            p, pct = yield from fetch_finnhub(fsym)
            src = "FH"
        except HTTPError as e:
            code = e.args[0] if e.args else 0
            if code == 429:
                log("TICKER", name, "Finnhub rate limit -> Yahoo this time")
            elif code == 401:
                fh_off = True
                log("TICKER", "Finnhub rejected the key (HTTP 401) -> Yahoo only")
            else:
                fh_bad.add(ysym)
                log("TICKER", name, "not available on Finnhub (HTTP {}) -> Yahoo".format(code))
        except ValueError as e:
            fh_bad.add(ysym)
            log("TICKER", name, "Finnhub gave no usable data ({}) -> Yahoo".format(e))
    if src == "YH":
        p, pct = yield from fetch_yahoo(ysym)
    quotes[ysym] = (p, pct)
    quotes_t = ticks_ms()
    return "{} {} {}% [{}]".format(name, fmt_price(p), fmt_pct(pct), src)


# The rain is kept as 64x64 cells of 4x4 radar pixels (zoom 7), 0-255 per cell. Your location is at 31.5, 31.5.
RADAR_X, RADAR_Y = 66, 32                    # your location on the screen, same as in radar_map.py
CELL_KM = 4 * 40075 * math.cos(math.radians(LAT)) / 32768
# radar value -> mm/h, from RainViewer's colour table and the usual Z = 200 R^1.6
RADAR_MM = ((56, 0.1), (76, 0.3), (110, 0.65), (126, 1), (140, 1.5), (156, 2.7), (165, 4.9), (184, 5.6), (200, 10), (216, 20), (235, 24), (256, 30))
radar = []               # [unix time, path, cells or None], oldest first
radar_host = ""
radar_due = None         # ticks of the next look for new pictures
radar_t = None           # ticks of the last successful look
radar_rain = None        # rain pixels on the map, added up over the coming hour; None = not known yet
radar_move = (0, 0)      # cells per minute
radar_end = RADAR_AHEAD  # minutes after the newest picture that the pictures reach far enough for
radar_buf = bytearray(6 * 1024)
radar_pool = [bytearray(4096) for _ in range(RADAR_FRAMES)]
radar_unzip = None


def radar_reserve():
    """Unpacking needs 32 KB in one piece. Between downloads an unpacker holds that much at the end of the memory,
    because new things are put at the start."""
    global radar_unzip
    radar_unzip = None
    gc.collect()
    gc.threshold(-1)                       # else it cleans up again after every second block
    fill = [None] * 40
    n = 0
    try:
        while n < 40:
            fill[n] = bytearray(4096)
            n += 1
    except MemoryError:
        pass
    at = [uctypes.addressof(x) if x else 0 for x in fill[:n]] if n == 40 else None
    if at is None:                           # memory is full now: make room for the list first
        fill[0] = None
        at = [uctypes.addressof(x) if x else 0 for x in fill[:n]]
    last = 0
    for i in range(8, n):
        if at[i - 8] and at[i] - at[i - 8] == 8 * 4096 and at[i] > at[last]:
            last = i
    if last:
        for i in range(last - 8, last + 1):
            fill[i] = None
    try:
        z = deflate.DeflateIO(io.BytesIO(b"\x78\x01\x01\x01\x00\xfe\xff\x00"), deflate.ZLIB)
        z.readinto(bytearray(1))
        radar_unzip = z
    except MemoryError:
        fill = None
        log("RADAR", "no 32 KB in one piece, free", gc.mem_free())
    gc.threshold(8192)


gc.threshold(8192)       # without it new values spread out over all free memory, and no 32 KB stay together
radar_reserve()
radar_par = array("i", [0] * 72)
try:
    with open("radar_map.bin", "rb") as f:       # made by radar_map.py: lines, gap around them, names, room for them
        radar_map = f.read(4096)
        if not f.read(3).startswith(b"v3"):
            radar_map = None
except OSError:
    radar_map = None


@micropython.viper
def radar_row(row: ptr8, acc: ptr16):
    """Add one line of coloured pixels to the cells."""
    p = 1
    for x in range(256):
        r = row[p]
        g = row[p + 1]
        b = row[p + 2]
        a = row[p + 3]
        p += 4
        if a < 255:                              # drizzle or cloud, mostly not reaching the ground
            v = (a - 60) * 28 >> 8
            if v < 0:
                v = 0
            elif v > 14:
                v = 14
        elif b >= 104 and r < 255:               # light to moderate: pale to dark blue
            v = 76 + ((221 - g) * 152 >> 8)
        elif r == 255 and b == 0:                # heavy: yellow to orange
            v = 184 + ((238 - g) * 77 >> 8)
        else:
            v = 255
        acc[x >> 2] += v


def radar_picture():
    global radar_unzip
    row = bytearray(1025)
    cells = next(b for b in radar_pool if not any(f[2] is b for f in radar))
    with open(RADAR_FILE, "rb") as f:
        z = deflate.DeflateIO(f, deflate.ZLIB)
        radar_unzip = z                      # frees the previous one, so the first read finds its 32 KB there
        gc.collect()
        for y in range(64):
            acc = array("H", [0] * 64)
            for _ in range(4):
                if z.readinto(row) != 1025 or row[0]:
                    raise ValueError("unexpected image data")
                radar_row(row, acc)
            for x in range(64):
                cells[y * 64 + x] = min(acc[x] >> 4, 255)
            yield
    return cells


@micropython.viper
def radar_diff(a: ptr8, b: ptr8, dx: int, dy: int) -> int:
    """How badly b fits on a moved by dx, dy."""
    x0 = dx if dx > 0 else 0
    x1 = 64 + dx if dx < 0 else 64
    y = dy if dy > 0 else 0
    y1 = 64 + dy if dy < 0 else 64
    total = 0
    n = 0
    while y < y1:
        i = y * 64
        j = (y - dy) * 64 - dx
        for x in range(x0, x1):
            d = b[i + x] - a[j + x]
            total += d * d
        n += x1 - x0
        y += 2
    return total * 8 // n


def radar_motion():
    """Speed of the rain in cells per minute, from the oldest and the newest picture."""
    have = [f for f in radar if f[2]]
    if len(have) < 2:
        return 0, 0
    a, b = have[0][2], have[-1][2]
    if max(a) < 60 or max(b) < 60:
        return 0, 0
    cost = lambda x, y: radar_diff(a, b, x, y) + (x * x + y * y) // 4
    best = None
    for y in range(-14, 15):
        row = min((cost(x, y), x, y) for x in range(-14, 15))
        best = row if best is None else min(best, row)
        yield
    _, x, y = best
    c = cost(x, y)
    l, r, u, d = cost(x - 1, y), cost(x + 1, y), cost(x, y - 1), cost(x, y + 1)
    if l + r > 2 * c:
        x += (l - r) / (2 * (l + r - 2 * c))
    if u + d > 2 * c:
        y += (u - d) / (2 * (u + d - 2 * c))
    t = (have[-1][0] - have[0][0]) / 60
    return x / t, y / t


@micropython.viper
def radar_field(cells: ptr8, buf: ptr8, par: ptr32):
    """Smooth the cells up to 128x64 pixels: rain in layer 0, heavier rain in layer 1."""
    for i in range(2048):
        buf[i] = 0
    step = par[2]
    fy = par[1]
    for y in range(64):
        cy = (fy + 32768) >> 16
        if 0 < cy < 63:
            u = (fy - (cy << 16)) >> 8
            w0 = (128 - u) * (128 - u) >> 7
            w2 = (128 + u) * (128 + u) >> 7
            w1 = 1024 - w0 - w2
            k = cy * 64
            for i in range(64):
                par[8 + i] = cells[k - 64 + i] * w0 + cells[k + i] * w1 + cells[k + 64 + i] * w2
            fx = par[0]
            k = (y >> 3) * 128
            bit = 1 << (y & 7)
            for x in range(128):
                cx = (fx + 32768) >> 16
                if 0 < cx < 63:
                    u = (fx - (cx << 16)) >> 8
                    w0 = (128 - u) * (128 - u) >> 7
                    w2 = (128 + u) * (128 + u) >> 7
                    v = par[7 + cx] * w0 + par[8 + cx] * (1024 - w0 - w2) + par[9 + cx] * w2
                    if v > 58720256:             # 56 of 255
                        buf[k + x] |= bit
                        if v > 134217728:        # 128 of 255
                            buf[1024 + k + x] |= bit
                fx += step
        fy += step


def radar_here(minutes):
    """Rain at your location in mm/h, this many minutes after the newest picture."""
    have = [f for f in radar if f[2]]
    new = have[-1][0]
    f = min(have, key=lambda f: abs(f[0] - new - minutes * 60))
    t = minutes - (f[0] - new) / 60
    x, y = 31.5 - radar_move[0] * t, 31.5 - radar_move[1] * t
    cx, cy = int(x + 0.5), int(y + 0.5)
    if not (0 < cx < 63 and 0 < cy < 63):
        return 0
    wx3, wy3 = [((0.5 - u) ** 2 / 2, 0.75 - u * u, (0.5 + u) ** 2 / 2) for u in (x - cx, y - cy)]
    v = sum(f[2][(cy + j - 1) * 64 + cx + i - 1] * wx3[i] * wy3[j] for i in range(3) for j in range(3))
    if v < RADAR_MM[0][0]:
        return 0
    for (v0, a), (v1, b) in zip(RADAR_MM, RADAR_MM[1:]):
        if v < v1:
            return a + (b - a) * (v - v0) / (v1 - v0)
    return RADAR_MM[-1][1]


@micropython.viper
def radar_edge(buf: ptr8, src: int, dst: int, wider: int):
    """Layer src one pixel wider or narrower, into layer dst."""
    s = src << 10
    t = dst << 10
    for i in range(1024):
        c = buf[s + i]
        x = i & 127
        l = buf[s + i - 1] if x > 0 else c
        r = buf[s + i + 1] if x < 127 else c
        u = c << 1 | (buf[s + i - 128] >> 7 if i > 127 else c & 1)
        d = c >> 1 | ((buf[s + i + 128] & 1) << 7 if i < 896 else c & 128)
        buf[t + i] = (c | l | r | u | d) if wider else (c & l & r & u & d)


@micropython.viper
def radar_and(buf: ptr8, a: int, b: int):
    a = a << 10
    b = b << 10
    for i in range(1024):
        buf[a + i] &= buf[b + i]


@micropython.viper
def radar_mix(buf: ptr8, lines: ptr8, out: ptr8):
    """Rain like the CO2 graph: a line, a black gap, then an even checkerboard. Heavier rain is solid."""
    for i in range(1024):
        rain = buf[i]
        heavy = buf[1024 + i]
        rim = rain & (buf[2048 + i] ^ 255)
        near = buf[4096 + i]
        v = buf[3072 + i] & (0xAA if i & 1 else 0x55) | rim
        v = v & (near & (rim ^ 255) ^ 255) | heavy
        m = lines[i]
        v = v & (lines[1024 + i] & rain & (heavy ^ 255) ^ 255) & (m & heavy ^ 255) | m & (heavy ^ 255)
        out[i] = v


@micropython.viper
def radar_names(names: ptr8, out: ptr8):
    for i in range(1024):
        out[i] = out[i] & (names[1024 + i] ^ 255) | names[i]


def radar_layers(minutes):
    """Rain at this many minutes after the newest picture, into radar_buf."""
    have = [f for f in radar if f[2]]
    new = have[-1][0]
    f = min(have, key=lambda f: abs(f[0] - new - minutes * 60))
    t = minutes - (f[0] - new) / 60
    step = RADAR_KM / 128 / CELL_KM
    radar_par[0] = int((31.5 - RADAR_X * step - radar_move[0] * t) * 65536)
    radar_par[1] = int((31.5 - RADAR_Y * step - radar_move[1] * t) * 65536)
    radar_par[2] = int(step * 65536)
    b = radar_buf
    radar_field(f[2], b, radar_par)
    radar_edge(b, 0, 2, 0)                   # drop specks: keep only what is near a spot that survives shrinking
    radar_edge(b, 2, 3, 0)
    radar_edge(b, 3, 4, 1)
    radar_edge(b, 4, 5, 1)
    radar_edge(b, 5, 4, 1)
    radar_and(b, 0, 4)
    radar_edge(b, 0, 2, 0)
    radar_edge(b, 2, 3, 0)
    radar_edge(b, 1, 4, 0)
    radar_edge(b, 4, 5, 0)
    radar_edge(b, 5, 4, 1)
    radar_edge(b, 4, 5, 1)
    radar_edge(b, 5, 4, 1)
    radar_and(b, 1, 4)
    radar_edge(b, 3, 5, 0)
    radar_and(b, 1, 5)
    radar_edge(b, 1, 4, 1)


def radar_lag():
    """Minutes since the newest picture."""
    new = [f for f in radar if f[2]][-1][0]
    return max(0, min(40, int(_t.time() - new) // 60)) if clock_set else 10


def radar_plan():
    """After a new picture: where is the rain going, how far ahead can we see, and does it reach the map?"""
    global radar_move, radar_end, radar_rain
    radar_move = yield from radar_motion()
    step = RADAR_KM / 128 / CELL_KM
    radar_end = RADAR_AHEAD + 40
    for v, at, size in ((radar_move[0], RADAR_X, 128), (radar_move[1], RADAR_Y, 64)):
        room = 30.5 - (at if v > 0 else size - at) * step
        if v:
            radar_end = min(radar_end, max(0, int(room / abs(v))))
    lag = radar_lag()
    n = 0
    for m in range(0, RADAR_AHEAD + 1, 10):
        if m + lag <= radar_end:
            radar_layers(m + lag)
            n += sum(1 for c in memoryview(radar_buf)[:1024] if c)
            yield
    radar_rain = n


def fetch_radar():
    """One download, in small steps so the screen keeps moving: the list when it is due, else the newest missing picture."""
    global radar, radar_host, radar_due, radar_t
    if radar_due is None or ticks_diff(ticks_ms(), radar_due) >= 0:
        d = json.loads((yield from http_get(RADAR_API, 4000)))
        have = {f[1]: f[2] for f in radar}
        radar = [[f["time"], f["path"], have.get(f["path"])] for f in d["radar"]["past"][-RADAR_FRAMES:]]
        radar_host = d["host"]
        radar_t = ticks_ms()
        radar_due = ticks_add(radar_t, RADAR_EVERY_MS)
        return "{} new pictures".format(radar_missing())
    f = ([None] + [f for f in radar if f[2] is None])[-1]
    if f is None:
        return "nothing new"
    yield from fetch_png("{}{}/256/7/{}/{}/2/0_0.png".format(radar_host, f[1], LAT, LON), 90000)
    f[2] = yield from radar_picture()
    if len(radar) - radar_missing() > 1:
        yield from radar_plan()
        return "picture in, rain {}, moving {:.0f} km/h".format(
            radar_rain, math.sqrt(radar_move[0] ** 2 + radar_move[1] ** 2) * CELL_KM * 60)
    return "picture in"


def radar_missing():
    return sum(1 for f in radar if f[2] is None)


def radar_ready(now):
    return radar_t is not None and ticks_diff(now, radar_t) < 40 * 60 * 1000 and any(f[2] for f in radar)


def ntp_answer(d):
    if len(d) >= 48 and d[0] & 7 == 4 and 0 < d[1] < 16:
        t = int.from_bytes(d[40:44], "big")
        t += (1 << 32 if t < 3913056000 else 0) - 2208988800            # seconds since 1900, starts again in 2036
        return t + (d[44] >> 7) if t > 1798675200 else None             # nothing from before this was written


def sync_clock():
    global clock_set
    for host in ("pool.ntp.org", "time.cloudflare.com", "time.google.com"):
        try:
            t = yield from udp_ask((yield from lookup(host)), 123, b"\x1b" + bytes(47), ntp_answer)
        except OSError:
            t = None
        if t:
            tm = _t.gmtime(t)
            RTC().datetime((tm[0], tm[1], tm[2], tm[6] + 1, tm[3], tm[4], tm[5], 0))
            clock_set = True
            lt = local_tuple()
            return "{} -> local {:02d}:{:02d}:{:02d} (offset {} h)".format(host, lt[3], lt[4], lt[5], tz_offset(t) // 3600)
        dns_known.pop(host, None)
    raise OSError("no time server answered")


def fetch_steps(name, fn):
    """Run a fetch, log start/result/duration, return True on success."""
    global t_fetch, net_fails
    gc.collect()
    t0 = ticks_ms()
    log("FETCH", name, "start | heap", gc.mem_free(), "| rssi", rssi())
    try:
        msg = fn()
        if not isinstance(msg, str):
            msg = yield from msg
        ok = True
        net_fails = 0
        stats[name + "_ok"] += 1
        log("FETCH", name, "OK in {} ms{} | {}".format(
            ticks_diff(ticks_ms(), t0),
            "" if name == "clock" else ", {} bytes".format(http_bytes), msg))
    except Exception as e:
        ok = False
        net_fails = net_fails + 1 if isinstance(e, OSError) else 0
        stats[name + "_fail"] += 1
        log("FETCH", name, "FAILED after {} ms: {}: {}".format(
            ticks_diff(ticks_ms(), t0), type(e).__name__, e))
    radar_reserve()
    t_fetch = ticks_ms()
    return ok


def local_min(now):
    """Minutes since midnight: real clock if synced, else extrapolated from the last weather fetch."""
    lt = local_tuple()
    if lt:
        return lt[3] * 60 + lt[4]
    return wx["min0"] + ticks_diff(now, wx["t0"]) // 60000


def wx_ok(now):
    return wx and 0 <= ticks_diff(now, wx["t0"]) < OLD_MS


def rain_soon(now):
    if not wx_ok(now) or not wx["rain"]:
        return None
    lt = local_tuple()
    if lt and "{:04d}-{:02d}-{:02d}".format(lt[0], lt[1], lt[2]) != wx["date"]:
        return None              # forecast is for yesterday, wait for the refresh
    r = wx["rain"]
    return None if local_min(now) >= r["end"] * 60 else r


def is_night(now):
    if not clock_set and not wx:
        return False             # no clock yet
    h = (local_min(now) // 60) % 24
    if NIGHT_START > NIGHT_END:
        return h >= NIGHT_START or h < NIGHT_END
    return NIGHT_START <= h < NIGHT_END


def night_oled(now):
    left = max(0, 60 - (local_min(now) - 60 * NIGHT_START) % 1440)
    return NIGHT_OLED + (EVENING_OLED - NIGHT_OLED) * left * left // 3600


def classify(code):
    if code == 0:
        return "sun", "Clear sky"
    if code == 1:
        return "sun", "Mostly clear"
    if code == 2:
        return "part", "Partly cloudy"
    if code == 3:
        return "cloud", "Overcast"
    if code in (45, 48):
        return "fog", "Fog"
    if 51 <= code <= 57:
        return "rain", "Drizzle"
    if 61 <= code <= 67:
        return "rain", "Rain"
    if 71 <= code <= 77 or code in (85, 86):
        return "snow", "Snow"
    if 80 <= code <= 82:
        return "rain", "Showers"
    if code >= 95:
        return "storm", "Thunderstorm"
    return "cloud", "Cloudy"


def uv_label(u):
    return "Low" if u < 3 else "Mod" if u < 6 else "High" if u < 8 else "VHigh" if u < 11 else "Xtrm"


# ================= LED =================
led_scale = 1.0


def set_led(v):
    led.duty_u16(int(v * led_scale))


def breathe(now, period):
    ph = (now % period) * 2 / period
    t = ph if ph < 1 else 2 - ph
    set_led(t * t * 65535)


def blink(now, period):
    set_led(65535 if (now % period) < period // 2 else 0)


def led_update(now, state, co2, age):
    if siren:
        blink(now, 200)
    elif state == WARMUP:
        breathe(now, 2000)
    elif state == ERROR:                       # one very dim short blink every 3 s
        set_led(ERR_LED if now % 3000 < 150 else 0)
    elif co2 < CO2_OK:
        set_led(6000 if age < 80 else 0)
    elif co2 < CO2_HIGH:
        breathe(now, 3000)
    elif co2 < CO2_UNSAFE:
        blink(now, 1000)
    else:
        blink(now, 300)


# ================= DRAWING PRIMITIVES =================
def ctext(s, y, c=1):
    oled.text(s, max(0, (128 - 8 * len(s)) // 2), y, c)


def big(s, x, y, k=2, c=1):
    """Text scaled up k times."""
    w = 8 * len(s)
    buf = bytearray(w)
    framebuf.FrameBuffer(buf, w, 8, framebuf.MONO_VLSB).text(s, 0, 0, 1)
    for i in range(w):
        col = buf[i]
        if col:
            for j in range(8):
                if (col >> j) & 1:
                    oled.fill_rect(x + i * k, y + j * k, k, k, c)


# DejaVu Sans Bold digits, 15x22 px, 1 bit, column-major (45 bytes each)
DIGITS = a2b_base64(
    "AMD4/P4/Dw8PP/78+MAAAP////8AAAAAAP////8AAAAHDx8/PDw8Px8PBwAAAAAAAB4P////AAAAAAAAAAAAAAAA////"
    "AAAAAAAAAAAAADw8Pz8/PDw8AAAAAAAeHg8PDw8f//78+AAAAAAAAMDg8Ph+Px8HAQAAAAA+Pz8/Pzw8PDw8PAAAAAAe"
    "Dw8PDw8f//7++AAAAAAAAA4ODh4f///58AAAAB4ePDw8PDw+Px8PBwAAAAAAAMDw/D//////AAAAAPD8/8/DwMD/////"
    "wMAAAAMDAwMDAwM/Pz8/AwMAAAD/////j4+Pjw8PAAAAAAAPDwcHBwcP///+/AAAAAAeHjw8PDw+Px8PBwAAAADg+Px+"
    "Hw8PDw8PDgAAAD//////DwcHD//+/PAAAAADDx8/PDw8Ph8fBwEAAA8PDw8PDw/P////PwAAAAAAAACA8P7/fw8BAAAA"
    "AAAAIDw/Px8DAAAAAAAAAAD8/v7/DwcP//7+/AAAAMDx+/8fDw4PH//78cAAAAMPHx8+PDg8Ph8fDwEAAOD8/v4fDw8P"
    "/v788AAAAAMPHz88ODg8v////x8AAAAcPDw8PDw+Hw8HAQAA")


def num_w(s):
    return sum(16 if c in "0123456789" else 5 if c == ":" else 9 for c in s) - 1


def big_num(s, x, y):
    """Large text: digits, minus, colon and degree sign (written as *)."""
    for ch in s:
        if ch == "-":
            oled.fill_rect(x, y + 11, 7, 3, 1)
            x += 9
        elif ch == ":":
            oled.fill_rect(x, y + 6, 3, 3, 1)
            oled.fill_rect(x, y + 15, 3, 3, 1)
            x += 5
        elif ch == "*":
            disc(x + 3, y + 3, 3)
            disc(x + 3, y + 3, 1, 0)
            x += 9
        else:
            i = int(ch) * 45
            glyph = framebuf.FrameBuffer(bytearray(DIGITS[i:i + 45]), 15, 24, framebuf.MONO_VLSB)
            oled.blit(glyph, x, y, 0)
            x += 16


def title_bar(title, tag=""):
    oled.fill_rect(0, 0, 128, 11, 1)
    for x in (0, 127):
        oled.pixel(x, 0, 0)
        oled.pixel(x, 10, 0)
    oled.text(title, 3, 2, 0)
    oled.text(tag, 125 - 8 * len(tag), 2, 0)


def disc(cx, cy, r, c=1):
    for dy in range(-r, r + 1):
        dx = int((r * r - dy * dy) ** 0.5)
        oled.hline(cx - dx, cy + dy, 2 * dx + 1, c)


def wrap(s, width=16, maxlines=6):
    lines, cur = [], ""
    for w in s.split():
        while len(w) > width:
            if cur:
                lines.append(cur)
                cur = ""
            lines.append(w[:width])
            w = w[width:]
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        lines[-1] = lines[-1][:13] + "..."
    return lines


# ================= WEATHER ICONS (icon box: cx+-17, cy+-16) =================
def cloud(cx, cy, c=1, g=0):
    disc(cx - 9, cy + 3, 5 + g, c)
    disc(cx - 1, cy - 2, 8 + g, c)
    disc(cx + 9, cy + 2, 6 + g, c)
    oled.fill_rect(cx - 9, cy + 3 - g, 19, 6 + 2 * g, c)


def cloud_o(cx, cy):
    cloud(cx, cy, 0, 2)          # dark outline so it sits in front of other shapes
    cloud(cx, cy, 1, 0)


def sun(cx, cy, now, r=7, r0=10, r1=14):
    disc(cx, cy, r)
    a0 = now / 1500
    for i in range(8):
        a = a0 + i * 0.7854
        ca, sa = math.cos(a), math.sin(a)
        oled.line(int(cx + ca * r0), int(cy + sa * r0),
                  int(cx + ca * r1), int(cy + sa * r1), 1)


def moon(cx, cy, now):
    disc(cx, cy, 10)
    disc(cx + 6, cy - 4, 9, 0)
    for i, (dx, dy) in enumerate(((10, -12), (14, 2), (4, 12))):
        if (now // 400 + i) % 3:
            oled.pixel(cx + dx, cy + dy, 1)


def draw_icon(kind, cx, cy, now, night=False):
    if kind == "sun":
        if night:
            moon(cx, cy, now)
        else:
            sun(cx, cy, now)
    elif kind == "part":
        if night:
            disc(cx + 6, cy - 7, 7)
            disc(cx + 9, cy - 9, 6, 0)
        else:
            sun(cx + 6, cy - 7, now, 5, 8, 11)
        cloud_o(cx - 2, cy + 5)
    elif kind == "cloud":
        cloud_o(cx, cy)
    elif kind == "fog":
        for i in range(4):
            off = ((now // 200 + i * 3) % 8) - 4
            oled.hline(cx - 13 + off + (i % 2) * 4, cy - 12 + i * 8, 26, 1)
    elif kind == "rain":
        cloud_o(cx, cy - 6)
        t = now // 70
        for i in range(4):
            x = cx - 11 + i * 7
            y = cy + 5 + (t + i * 3) % 9
            oled.line(x, y, x - 2, y + 3, 1)
    elif kind == "snow":
        cloud_o(cx, cy - 6)
        t = now // 120
        for i in range(4):
            x = cx - 10 + i * 7 + (t + i) % 3 - 1
            y = cy + 6 + (t + i * 4) % 10
            oled.fill_rect(x, y, 2, 2, 1)
    else:  # storm
        cloud_o(cx, cy - 7)
        if (now // 250) % 3:
            for o in (0, 1):
                oled.line(cx + 3 + o, cy + 2, cx - 3 + o, cy + 9, 1)
                oled.line(cx - 3 + o, cy + 9, cx + 2 + o, cy + 9, 1)
                oled.line(cx + 2 + o, cy + 9, cx - 3 + o, cy + 16, 1)


# ================= SCREENS =================
def draw_warmup(now, start):
    oled.fill(0)
    oled.text("SCD4x", 44, 6)
    oled.text("warming up", 24, 18)
    oled.rect(4, 36, 120, 10, 1)
    t = (now // 8) % 200
    x = t if t < 100 else 200 - t
    oled.fill_rect(6 + x, 38, 16, 6, 1)
    oled.text("waiting {}s".format(ticks_diff(now, start) // 1000), 16, 54)


bme_fb = None
scd_fault = "No new data"


def draw_fallback(now, age):
    oled.fill(0)
    title_bar("CO2 OFFLINE")
    if bme_fb:
        t, p, h = bme_fb
        rh = "{:.0f}%".format(h)
        big("{:.1f}C".format(t), 0, 15, 2)
        oled.text(rh, 128 - 8 * len(rh), 15)
        oled.text("P {:.0f} hPa".format(p), 0, 34)
    else:
        oled.text("BME280 no data", 0, 20)
    if co2 is not None:
        oled.text("Last {}ppm {}m".format(co2, min(age // 60000, 99)), 0, 44)
    ctext(scd_fault if (now // 1500) % 2 else "Retrying...", 55)


bar_w = 0.0
hist = []


wifi_bars = 0


def draw_wifi(x, y, bars):
    if not wifi_was:
        oled.line(x, y, x + 8, y + 7, 1)               # no connection: small cross
        oled.line(x, y + 7, x + 8, y, 1)
        return
    for i in range(4):
        h = 2 + 2 * i
        if i < bars:
            oled.fill_rect(x + i * 3, y + 8 - h, 2, h, 1)
        else:
            oled.pixel(x + i * 3, y + 7, 1)


def icon_temp(x, y):
    oled.rect(x + 2, y, 3, 5, 1)
    oled.fill_rect(x + 1, y + 4, 5, 4, 1)
    oled.fill_rect(x + 3, y + 2, 1, 3, 1)


def icon_drop(x, y):
    oled.line(x + 3, y, x + 1, y + 3, 1)
    oled.line(x + 3, y, x + 5, y + 3, 1)
    disc(x + 3, y + 4, 3)


def icon_gauge(x, y):
    disc(x + 3, y + 4, 3)
    oled.line(x + 3, y + 4, x + 5, y + 2, 0)


def draw_run(now, co2, temp, hum, pres, age):
    global bar_w
    oled.fill(0)

    # ---- header: time | date | sample pulse | Wi-Fi ----
    lt = local_tuple()
    if lt:
        oled.text("{:02d}{}{:02d}".format(lt[3], ":" if lt[5] % 2 == 0 else " ", lt[4]), 0, 0)
        oled.text("NL off" if nl_off(now) and lt[5] % 6 < 2 else "{} {}".format(DAYS[lt[6]], lt[2]), 48, 0)
    else:
        oled.text("--:--", 0, 0)
    if age < 450:
        s = 2 + age // 75
        oled.rect(102 - s // 2, 4 - s // 2, s, s, 1)
    else:
        oled.fill_rect(101, 3, 3, 3, 1)
    if USE_WIFI:
        draw_wifi(115, 0, wifi_bars)
    oled.hline(0, 9, 128, 1)

    # ---- big CO2 value ----
    big_num(str(min(co2, 9999)), 0, 13)

    # ---- temperature / humidity / pressure ----
    t = "{:.1f}C".format(temp)
    if len(t) > 5:
        t = "{:.0f}C".format(temp)
    icon_temp(78, 12)
    oled.text(t, 87, 12)
    icon_drop(78, 22)
    oled.text("{:.0f}%".format(hum), 87, 22)
    icon_gauge(78, 32)
    oled.text("{:.0f}".format(pres) if pres else "--", 87, 32)

    # ---- unit + trend (about the last minute) ----
    oled.text("ppm", 0, 38)
    if len(hist) >= 12:
        d = max(-999, min(999, co2 - hist[0]))
        if d >= TREND_PPM:
            for r in range(5):
                oled.hline(34 - r, 39 + r, 2 * r + 1, 1)
        elif d <= -TREND_PPM:
            for r in range(5):
                oled.hline(30 + r, 39 + r, 9 - 2 * r, 1)
        else:
            oled.fill_rect(30, 41, 9, 2, 1)
        oled.text(("+" if d > 0 else "") + str(d), 44, 38)

    # ---- eased CO2 bar (400..2000 ppm), notches at 800 / 1200 ----
    target = max(0, min(122, (co2 - 400) * 122 // 1600))
    bar_w += (target - bar_w) * 0.25
    w = int(bar_w)
    oled.hline(2, 47, 124, 1)
    oled.hline(2, 54, 124, 1)
    oled.vline(0, 49, 4, 1)
    oled.vline(127, 49, 4, 1)
    for x in (1, 126):
        oled.pixel(x, 48, 1)
        oled.pixel(x, 53, 1)
    oled.fill_rect(3, 49, w, 4, 1)
    for lim in (CO2_OK, CO2_HIGH):
        x = 3 + (lim - 400) * 122 // 1600
        oled.vline(x, 49, 4, 0 if x < 3 + w else 1)

    # ---- status word ----
    if co2 < CO2_OK:
        msg = "Fresh air"
    elif co2 < CO2_HIGH:
        msg = "OK"
    elif co2 < CO2_BAD:
        msg = "Stuffy"
    elif co2 < CO2_UNSAFE:
        msg = "Very stuffy"
    else:
        msg = "UNSAFE! AIR OUT"
    if co2 < CO2_HIGH or (now // 400) % 2:
        ctext(msg, 56)


graph = array("H")


def graph_add(ppm):
    global graph
    graph.append(min(ppm, 65535))
    if len(graph) > 120:
        graph = graph[-120:]


def draw_graph():
    oled.fill(0)
    title_bar("CO2 3h", "{}ppm".format(co2))
    top = 1200
    while top < max(graph):
        top += 400 if top < 2000 else 1000
    y0, h = 62, 48                                      # baseline = 400 ppm
    for lim in (CO2_OK, CO2_HIGH, CO2_BAD, CO2_UNSAFE):
        if lim <= top:
            y = y0 - (lim - 400) * h // (top - 400)
            for x in range(0, 128, 4):
                oled.pixel(x, y, 1)
    x = 128 - len(graph)
    prev = None
    for v in graph:
        y = y0 - max(0, min(h, (v - 400) * h // (top - 400)))
        for yy in range(y + 2 + (x + y) % 2, 64, 2):    # checkered fill under the line
            oled.pixel(x, yy, 1)
        oled.line(x, y, x, y if prev is None else prev, 1)
        prev = y
        x += 1
    peak = "max {}".format(max(graph))
    oled.fill_rect(0, 13, 8 * len(peak) + 2, 9, 0)
    oled.text(peak, 0, 13)


def draw_night(state):
    oled.fill(0)
    ctext(tstr(), 20)
    ctext("{} ppm".format(co2) if state == RUN else "CO2 offline", 36)
    s = "NL-Alert offline" if nl_off(ticks_ms()) else sky.hint() if sky and clock_set else None
    if s:
        ctext(s, 54)


def alert_part(now):
    return ticks_diff(now, alert_t) // 4500 % ((len(alerts[0][1]) + 4) // 5)


def draw_alert(now):
    lines, i = alerts[0][1], alert_part(now)
    oled.fill(0)
    title_bar("NL-ALERT", "{}/{}".format(i + 1, (len(lines) + 4) // 5))
    for k, ln in enumerate(lines[5 * i:5 * i + 5]):
        oled.text(ln, 0, 14 + 10 * k)


def draw_weather(now):
    kind, label = classify(wx["code"])
    oled.fill(0)
    draw_icon(kind, 20, 16, now, wx["night"])
    t = "{}*".format(int(round(wx["temp"])))
    big_num(t, 44 + (84 - num_w(t)) // 2, 5)
    ctext(label, 35)
    oled.hline(0, 45, 128, 1)
    ctext("Rain chance {}%".format(wx["pmax"]), 47)
    ctext("UV max {} {}".format(wx["uv"], uv_label(wx["uv"])), 56)


def draw_rain(now):
    r = rain_soon(now)
    if r is None:
        draw_weather(now)
        return
    mins = r["start"] * 60 - local_min(now)
    oled.fill(0)
    if (now // 600) % 2:
        oled.fill_rect(0, 0, 128, 12, 1)
        oled.text("RAIN WARNING", 16, 2, 0)
    else:
        oled.rect(0, 0, 128, 12, 1)
        oled.text("RAIN WARNING", 16, 2, 1)
    draw_icon("rain", 22, 38, now)
    if mins <= 0:
        big("NOW", 46, 18, 2)
        line2 = "till {:02d}:00".format(r["end"]) if r["end"] < 24 else "till late"
    else:
        big_num("{:02d}:00".format(r["start"]), 46, 14)
        line2 = ("in {}min".format(mins) if mins < 60
                 else "in {}h{:02d}m".format(mins // 60, mins % 60))
    t = "{}% chance".format(r["peak"])
    oled.text(t, min(46, 128 - 8 * len(t)), 38)
    oled.text(line2, 46, 50)


def draw_radar(now):
    if not radar_ready(now):
        oled.fill(0)
        ctext("Loading radar" if wifi_was else "No Wi-Fi", 22)
        oled.fill_rect(40 + now // 300 % 4 * 14, 40, 6, 6, 1)
        return
    lag = radar_lag()
    t = ticks_diff(now, page_t0)
    m = min(0, t // 100 - RADAR_PAST) if t < 3000 else (t - 3000) // 150
    m = min(m, RADAR_AHEAD, max(0, radar_end - lag)) if radar_rain is not None else min(m, 0)
    radar_layers(m + lag)
    radar_mix(radar_buf, radar_map or bytes(2048), oled.buffer)
    if radar_map:
        radar_names(memoryview(radar_map)[2048:], oled.buffer)
    else:
        disc(RADAR_X, RADAR_Y, 4, 0)
        oled.ellipse(RADAR_X, RADAR_Y, 3, 3, 1)
    new = [f for f in radar if f[2]][-1][0]
    u = new + (lag + m) * 60
    if m:                                    # steps of 5 minutes, else the numbers change too fast to read
        u = (u + 150) // 300 * 300
    mm = radar_here((u - new) / 60)
    u = (u + tz_offset(u)) % 86400 // 60
    label = "{:02d}:{:02d}".format(u // 60, u % 60)
    if small_font:
        label += " {}mm/h".format("0" if not mm else "{:.1f}".format(mm) if mm < 9.95 else int(mm + 0.5))
    w = (5 if small_font else 8) * len(label) + 3
    oled.fill_rect(0, 0, w, 10, 0)
    oled.hline(0, 10, w + 1, 1)
    oled.vline(w, 0, 11, 1)
    if small_font:
        for i, c in enumerate(label):
            k = 5 * (ord(c) - 32)
            oled.blit(framebuf.FrameBuffer(bytearray(small_font[k:k + 5]), 5, 8, framebuf.MONO_VLSB), 2 + 5 * i, 1)
    else:
        oled.text(label, 1, 1)


def draw_news(now, idx):
    if not news:
        return
    idx %= len(news)
    oled.fill(0)
    title_bar("NEWS", "{}/{}".format(idx + 1, len(news)))
    n = ticks_diff(now, page_t0) // 25                # typewriter effect
    for k, ln in enumerate(wrap(news[idx])):
        if n <= 0:
            break
        oled.text(ln[:n], 0, 14 + k * 8)
        n -= len(ln)


try:
    with open("font5x8.bin", "rb") as f:
        small_font = f.read()
except OSError:
    small_font = None


verse_page = bytearray(1024)               # the page as far as it is written
verse_fb = framebuf.FrameBuffer(verse_page, 128, 64, framebuf.MONO_VLSB)
verse_pos = [None, 0]                      # which page is on it, letters written


def verse_text(f, fb, s, x, y, bold=0):
    for c in s:
        i = ord(c) - 32
        if i:
            f.seek(VERSE_GLYPHS + 2280 * bold + 24 * i)
            fb.blit(framebuf.FrameBuffer(bytearray(f.read(24)), 12, 16, framebuf.MONO_VLSB), x, y - 11, 0)
        x += verse_art[95 * bold + i]
    return x


def verse_sprite(f, at, w, h, x, y):
    f.seek(at)
    verse_fb.blit(framebuf.FrameBuffer(bytearray(f.read(w * h // 8)), w, h, framebuf.MONO_VLSB), x, y, 0)


@micropython.viper
def verse_fade(old: ptr8, new: ptr8, mask: ptr8):
    """Swap old for new in the pixels of an 8x8 mask."""
    for i in range(1024):
        m = mask[i & 7]
        old[i] = old[i] & (m ^ 255) | new[i] & m


def draw_verse(now, part):
    ref, pages = verse
    lines = pages[min(part, len(pages) - 1)]
    top = (28, 26, 28, 25)[len(lines) - 1]
    with open("verse.bin", "rb") as f:
        if verse_pos[0] != page_t0:
            verse_pos[:] = page_t0, 0
            f.seek(VERSE_FRAME)
            f.readinto(verse_page)
            bold = 1 if verse_width(ref, 1) <= 124 else 0
            w = verse_width(ref, bold)
            x = (128 - w) // 2 + 1
            verse_text(f, verse_fb, ref, x, 11, bold)
            if x > 18:
                verse_sprite(f, VERSE_FRAME + 1024, 14, 16, x - 18, 3)
                verse_sprite(f, VERSE_FRAME + 1052, 14, 16, x + w + 3, 3)
            if len(lines) < 3:
                verse_sprite(f, VERSE_FRAME + 1080, 92, 24, 18, top + 11 * len(lines) - 7)
        t = ticks_diff(now, page_t0) - (300 if part == 0 else 0)
        if t < 900:                          # the pillars fade in, on a next page only the text changes
            if part == 0:
                oled.fill(0)
            verse_fade(oled.buffer, verse_page, memoryview(verse_art)[254 + 8 * max(0, min(8, t // 100)):])
            return
        n = (t - 900) // 45
        old = verse_pos[1]
        verse_pos[1] = n
        pen = None
        for i, s in enumerate(lines):
            if n <= 0:
                break
            x = (128 - verse_width(s)) // 2 + 1
            y = top + 11 * i
            done = min(len(s), max(0, old))
            x = verse_text(f, verse_fb, s[done:n], x + verse_width(s[:done]), y)
            if n <= len(s):
                pen = x, y
            old -= len(s)
            n -= len(s)
    oled.buffer[:] = verse_page
    if pen:                                  # the quill
        x, y = pen[0], pen[1] - 14 + now // 100 % 2
        for k, key in ((222, 1), (190, 0)):
            oled.blit(framebuf.FrameBuffer(bytearray(verse_art[k:k + 32]), 16, 16, framebuf.MONO_VLSB), x, y, key)


def draw_ticker(now, idx):
    idx %= len(TICKER_PAGES)
    title, rows = TICKER_PAGES[idx]
    oled.fill(0)
    title_bar(title, "{}/{}".format(idx + 1, len(TICKER_PAGES)))
    shown = ticks_diff(now, page_t0) // 150 + 1            # rows appear one after another
    for i, (name, sym, _f) in enumerate(rows):
        if i >= shown:
            break
        y = 14 + i * 12
        oled.text(name, 0, y)
        q = quotes.get(sym)
        if not q:
            oled.text("--", 72, y)
            continue
        price, pct = q
        s = fmt_price(price)
        oled.text(s, 92 - 8 * len(s), y)
        v = fmt_pct(pct)
        x = 94 + (34 - 8 * len(v)) // 2
        if pct >= 0:                                       # gain: filled box, loss: outlined box
            oled.fill_rect(94, y - 1, 34, 10, 1)
            oled.text(v, x, y, 0)
        else:
            oled.rect(94, y - 1, 34, 10, 1)
            oled.text(v, x, y, 1)


# ================= SKY: MOON, PLANETS, STARS (sky.py) =================
try:
    import sky as _sky
    sky = _sky.Sky(oled, small_font, radar_buf, LAT, LON, tz_offset)
    SHOW_MS.update((P_MOON + i, ms) for i, ms in enumerate(_sky.SHOW_MS))
except (ImportError, OSError, ValueError) as e:
    sky = None
    log("SKY", "no sky pages:", e)


def sky_open(p):
    t0 = ticks_ms()
    try:
        sky.open(p - P_MOON, int(_t.time()))
        log("SKY", "page", p - P_MOON, "ready in", ticks_diff(ticks_ms(), t0), "ms | heap", gc.mem_free())
        return True
    except Exception as e:
        log("SKY", "page", p - P_MOON, "failed:", type(e).__name__, e)
        return False


def sky_look():
    try:
        return sky.look()
    except Exception as e:
        log("SKY", "check failed:", type(e).__name__, e)
        return ()


# ================= PAGE CHOICE =================
fest_t = None
page_seen = {}                             # page -> turn in which it was last shown


def pick_page(now, turn):
    """The next pages to show: one page, or all parts of the verse."""
    global fest_t
    can = []
    if len(graph) >= 8:
        can.append(P_GRAPH)
    if theme_now()[0] and (fest_t is None or ticks_diff(now, fest_t) > FEST_EVERY_MS):
        can.append(P_FEST)
    if wx_ok(now):
        can.append(P_WX)
        if rain_soon(now):
            can.append(P_RAIN)
    if radar_ready(now):
        can.append(P_RADAR)
    if verse:
        can.append(P_VERSE)
    if news:
        can.append(P_NEWS)
    if quotes:
        can.append(P_TICK)
    if sky and clock_set and not (job is not None and job_name == "radar"):      # they share radar_buf
        can.extend((P_MOON, P_STARS, P_EVENTS))
        can.extend(p for p, ok in zip((P_PLANET, P_METEORS, P_AURORA), sky_look()) if ok)
    best, p = 0, None
    for q in can:
        c = RADAR_RAIN_CHANCE if q == P_RADAR and (radar_rain or 0) >= 8 else CHANCE[q]
        c *= min(30, turn - page_seen.get(q, turn - 12)) * random.randrange(40, 160)
        if c > best and turn - page_seen.get(q, -9) > 1:
            best, p = c, q
    if p is None:
        return []
    page_seen[p] = turn
    if p >= P_MOON and not sky_open(p):
        return []
    if p == P_FEST:
        fest_t = now
    if p == P_VERSE:
        return [(p, i) for i in range(len(verse[1]))]
    if p == P_NEWS:
        return [(p, random.randrange(len(news)))]
    if p == P_TICK:
        return [(p, random.choice([i for i, (_, rows) in enumerate(TICKER_PAGES) if any(r[1] in quotes for r in rows)]))]
    return [(p, 0)]


# ================= FESTIVE: HOLIDAYS + SNOW =================
def easter(y):
    """Gregorian Easter Sunday -> (month, day)."""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    n = h + l - 7 * m + 114
    return n // 31, n % 31 + 1


def dn(y, m, d):
    return _t.mktime((y, m, d, 12, 0, 0, 0, 0)) // 86400          # day number


def weekday(y, m, d):
    return _t.localtime(_t.mktime((y, m, d, 12, 0, 0, 0, 0)))[6]   # Mon=0 .. Sun=6


def theme_for(y, m, d):
    """Holiday theme for a date -> (name, arg). arg = candles for advent."""
    if m == 12 and 24 <= d <= 26:
        return "xmas", 0
    if m == 1 and d == 1:
        return "newyear", y
    if (m == 12 and d >= 27) or (m == 1 and d <= 5):
        return "yule", 0
    if m == 1 and d == 6:
        return "epiphany", 0
    t = dn(y, m, d)
    if m in (11, 12):
        x24 = dn(y, 12, 24)
        adv1 = x24 - (weekday(y, 12, 24) + 1) % 7 - 21               # first Advent Sunday
        if adv1 <= t < x24:
            return "advent", min(4, (t - adv1) // 7 + 1)
    if 3 <= m <= 6:
        em, ed = easter(y)
        off = t - dn(y, em, ed)
        for o, name in ((-7, "palm"), (-2, "goodfri"), (0, "easter"), (1, "eggs"),
                        (39, "ascension"), (49, "pentecost"), (50, "pentecost")):
            if off == o:
                return name, 0
    return None, 0


_th_key = None
_th_val = (None, 0)
SNOW = {"xmas": 30, "yule": 14, "advent": 10}      # flakes on screen per theme


def theme_now():
    global _th_key, _th_val
    if not FESTIVE:
        return None, 0
    if FESTIVE_TEST:
        if FESTIVE_TEST.startswith("newyear"):
            return "newyear", int(FESTIVE_TEST[7:])
        if FESTIVE_TEST[-1].isdigit():
            return FESTIVE_TEST[:-1], int(FESTIVE_TEST[-1])
        return FESTIVE_TEST, 0
    lt = local_tuple()
    if not lt:
        return None, 0
    key = (lt[0], lt[1], lt[2])
    if key != _th_key:
        _th_key, _th_val = key, theme_for(*key)
    return _th_val


flakes = []


def draw_snow(dens):
    """Falling snow, drawn only on empty pixels so it never hides text."""
    while len(flakes) > dens:
        flakes.pop()
    while len(flakes) < dens:
        flakes.append([random.randrange(128), random.randrange(640),
                       random.randrange(3, 9), random.randrange(628)])
    for f in flakes:
        f[1] += f[2]
        f[3] = (f[3] + 12) % 628             # whole numbers: decimals would end up all over the memory
        if f[1] >= 640:
            f[0], f[1], f[2] = random.randrange(128), 0, random.randrange(3, 9)
        x = f[0] + int(2 * math.sin(f[3] / 100))
        y = f[1] // 10
        if 0 <= x < 128 and oled.pixel(x, y) == 0:
            oled.pixel(x, y, 1)


shown_key = None
last_buf = bytearray(1024)
old_buf = None
slide_t = 0


def slide(now, key):
    """Push the old page out to the left while the new one comes in."""
    global shown_key, old_buf, slide_t
    if key != shown_key:
        if SLIDE_MS and shown_key is not None and not night:
            old_buf = bytes(last_buf)
            slide_t = now
        shown_key = key
    if old_buf is None:
        last_buf[:] = oled.buffer
        return
    off = ticks_diff(now, slide_t) * 128 // SLIDE_MS
    if night or not 0 <= off < 128:
        old_buf = None
        last_buf[:] = oled.buffer
        return
    for r in range(0, 1024, 128):
        oled.buffer[r:r + 128] = old_buf[r + off:r + 128] + oled.buffer[r:r + off]


def present(now, key):
    """Overlay effects, then push the frame to the display."""
    n = 0 if night or midnight is not None or (page in (P_RADAR, P_VERSE) or page >= P_MOON) else SNOW.get(theme_now()[0], 0)     # snow would look like rain or stars
    if n:
        draw_snow(n)
    elif flakes:
        del flakes[:]
    slide(now, key)
    oled.show()


def tstr():
    lt = local_tuple()
    return "{:02d}:{:02d}".format(lt[3], lt[4]) if lt else "--:--"


def star4(cx, cy, r):
    """4-point sparkle star."""
    for dy in range(-r, r + 1):
        half = (r - abs(dy)) * 3 // r
        oled.hline(cx - half, cy + dy, 2 * half + 1, 1)
    for dx in range(-r, r + 1):
        half = (r - abs(dx)) * 3 // r
        oled.vline(cx + dx, cy - half, 2 * half + 1, 1)


TREE_LIGHTS = ((0, 19), (-3, 28), (3, 27), (-5, 37), (0, 35), (5, 38),
               (-10, 43), (-3, 42), (5, 44), (11, 43))


def draw_tree(now, th):
    ctext("Merry Christmas" if th == "xmas" else "Happy Holidays", 0)
    star4(64, 12, 5 if (now // 400) % 4 else 3)
    for y0, h, hw in ((15, 11, 7), (24, 12, 11), (33, 13, 15)):
        for r in range(h):
            half = 1 + r * hw // (h - 1)
            oled.hline(64 - half, y0 + r, 2 * half + 1, 1)
    oled.fill_rect(61, 46, 7, 5, 1)
    for i, (dx, y) in enumerate(TREE_LIGHTS):                # blinking lights
        if (now // 350 + i * 2) % 4 < 2:
            oled.fill_rect(64 + dx, y, 2, 2, 0)
    ctext(tstr(), 56)


def draw_wreath(now, n):
    n = max(1, min(4, n))
    ctext(("1st", "2nd", "3rd", "4th")[n - 1] + " Advent", 0)
    disc(64, 44, 17)
    disc(64, 44, 11, 0)
    for i, dx in enumerate((-12, -4, 4, 12)):
        x = 64 + dx
        yb = 44 - int((289 - dx * dx) ** 0.5) + 3            # candle base on the ring
        oled.fill_rect(x - 2, yb - 11, 5, 10, 0)
        oled.fill_rect(x - 1, yb - 10, 3, 10, 1)
        if i < n:                                            # lit candle with flicker
            top = yb - 10
            oled.fill_rect(x - 1, top - 3, 3, 2, 1)
            oled.pixel(x, top - 4, 1)
            if (now // 90 + i * 3) % 3:
                oled.pixel(x, top - 5, 1)
            oled.pixel(x + 3, top - 4 + (now // 120 + i) % 3, 1)
    oled.text(tstr(), 0, 30)
    lt = local_tuple()
    if lt:
        days = dn(lt[0], 12, 25) - dn(lt[0], lt[1], lt[2])
        oled.text("Xmas", 90, 26)
        oled.text("in", 90, 36)
        oled.text("{}d".format(days), 90, 46)


def draw_epiphany(now):
    r = 17 + int(2.5 * math.sin(now / 350))
    star4(64, 30, r)
    for i in range(4):                                       # diagonal rays
        a = 0.785 + i * 1.571
        oled.line(int(64 + math.cos(a) * 7), int(30 + math.sin(a) * 7),
                  int(64 + math.cos(a) * 15), int(30 + math.sin(a) * 15), 1)
    for i, (x, y) in enumerate(((14, 20), (30, 46), (100, 18), (112, 42),
                                (20, 36), (96, 48), (44, 14), (84, 12))):
        ph = (now // 250 + i) % 3
        if ph == 0:
            star4(x, y, 3)
        elif ph == 1:
            oled.pixel(x, y, 1)
    ctext("Epiphany", 56)


def draw_palm(now):
    oled.line(64, 52, 64, 10, 1)
    for i in range(7):
        y = 50 - i * 5
        ln = max(6, 26 - i * 3)
        sw = int(2 * math.sin(now / 500 + i * 0.6))
        for sd in (-1, 1):
            oled.line(64, y, 64 + sd * ln, y - ln // 2 + sw, 1)
            oled.line(64, y + 1, 64 + sd * ln, y - ln // 2 + sw + 1, 1)
    ctext("Palm Sunday", 56)


def draw_goodfriday(now):
    oled.fill_rect(61, 5, 6, 46, 1)
    oled.fill_rect(49, 16, 30, 6, 1)
    for x in range(0, 128, 4):
        oled.pixel(x, 51, 1)
    ctext("Good Friday", 56)


def draw_easter(now):
    p = min(100, (now // 60) % 140)                          # sun rises behind the cross, then holds
    cy = 62 - p * 36 // 100
    sun(64, cy, now, 15, 18, 26)
    oled.fill_rect(0, 52, 128, 12, 0)                        # horizon hides the lower sun
    oled.hline(0, 52, 128, 1)
    oled.fill_rect(60, 4, 9, 48, 0)                          # dark outline so the cross stands out
    oled.fill_rect(50, 14, 29, 9, 0)
    oled.fill_rect(62, 6, 5, 46, 1)
    oled.fill_rect(52, 16, 25, 5, 1)
    ctext("Happy Easter", 56)


def egg(cx, cy, w, h, pat):
    for dy in range(-h, h + 1):
        f = dy / h
        half = int(w * math.sqrt(max(0, 1 - f * f)) * (1 + 0.18 * f))
        oled.hline(cx - half, cy + dy, 2 * half + 1, 1)
        if pat == 0 and dy % 7 == 0:
            oled.hline(cx - half, cy + dy, 2 * half + 1, 0)
        elif pat == 1 and dy % 4 == 0:
            for xx in range(-half, half + 1, 2):
                oled.pixel(cx + xx, cy + dy, 0)
        elif pat == 2:
            for xx in range(-half, half + 1):
                if (xx + dy) % 6 == 0:
                    oled.pixel(cx + xx, cy + dy, 0)


def draw_eggs(now):
    for i, cx in enumerate((24, 64, 104)):
        off = int(abs(math.sin(now / 400 + i * 1.3)) * 8)
        egg(cx, 36 - off, 10, 14, i)
        oled.hline(cx - 6 + off // 2, 52, 12 - off, 1)      # shadow shrinks as it jumps
    ctext("Easter Monday", 56)


def draw_ascension(now):
    for i in range(9):                                       # light rays fanning out
        a = 0.44 + i * 0.284
        ln = 26 + 3 * ((now // 150 + i) % 2)
        oled.line(int(64 + math.cos(a) * 14), int(18 + math.sin(a) * 14),
                  int(64 + math.cos(a) * ln), int(18 + math.sin(a) * ln), 1)
    cloud_o(64, 16)
    for i in range(8):                                       # dots rising to the cloud
        x = 22 + i * 12
        y = 52 - (now // 50 + i * 9) % 30
        oled.fill_rect(x, y, 2, 2, 1)
    ctext("Ascension Day", 56)


def flame(cx, base, h, w, now, seed, c):
    """Flame: round bulb at the bottom, tapering to a wavy tip."""
    for r in range(h):
        p = r / h
        if p < 0.3:
            half = w * math.sqrt(max(0, 1 - ((p - 0.3) / 0.3) ** 2))
        else:
            half = w * (1 - (p - 0.3) / 0.7) ** 1.3
        sway = int(3 * p * math.sin(now / 170 + seed + p * 3))
        oled.hline(cx + sway - int(half), base - r, 2 * int(half) + 1, c)


def draw_pentecost(now):
    for i, (cx, bh) in enumerate(((36, 28), (64, 36), (92, 28))):
        h = bh + int(3 * math.sin(now / 130 + i * 2))
        flame(cx, 50, h, 10, now, i * 2, 1)
        flame(cx, 47, h * 55 // 100, 4, now, i * 2, 0)
    for i in range(6):                                       # sparks
        x = 24 + i * 16 + int(2 * math.sin(now / 200 + i))
        oled.pixel(x, 50 - (now // 40 + i * 13) % 45, 1)
    ctext("Pentecost", 56)


SPARKS = [(int(64 * math.cos(i * math.pi / 12)), int(64 * math.sin(i * math.pi / 12))) for i in range(24)]


def firework(seed, t):
    """One rocket: 700 ms up, then it bursts and falls."""
    a = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    x0, y0, size, kind = 12 + (a >> 4) % 104, 8 + (a >> 11) % 26, 16 + (a >> 16) % 16, (a >> 21) % 3
    if t < 700:
        y = 63 - (63 - y0) * t * (1400 - t) // 490000
        for i in range(4):
            if i < 2 or (t // 50 + i) % 2:
                oled.pixel(x0 + (i > 2), y + 2 * i, 1)
        return
    t -= 700
    if t < 100:
        disc(x0, y0, 3)
    left = 1900 - t
    r = size * (3610000 - left * left) // 3610000
    fall = (16 if kind == 2 else 8) * t * t // 3610000
    tail = r * (6 if kind == 2 else 4) // 8 if t < 900 else r - 1
    for i, (dx, dy) in enumerate(SPARKS):
        if t > 1100 and (i + t // 90) % 3:
            continue
        q = r // 2 if kind == 1 and i % 2 else r
        x, y = x0 + dx * q // 64, y0 + dy * q // 64 + fall
        if t < 900 and i % 2 == 0:
            oled.line(x0 + dx * tail // 64, y0 + dy * tail // 64 + fall * 2 // 3, x, y, 1)
        else:
            oled.pixel(x, y, 1)


def draw_new_year(now, year):
    oled.fill(0)
    if boom_t is not None:
        t = ticks_diff(now, boom_t)
        for i, a in enumerate(boom[0]):
            if a <= t < a + 2600:
                firework(7 * i + 3, t - a)
        if 7500 < t < 14500:
            return
    else:
        for i in range(6):
            t = now + 433 * i
            firework(6 * (t // 2600) + i, t % 2600)
        if ticks_diff(now, page_t0 if midnight is None else 0) % 9000 > 5500:
            return
    s = str(year)
    w = num_w(s)
    oled.fill_rect(62 - w // 2, 18, w + 4, 26, 0)
    big_num(s, 64 - w // 2, 20)
    oled.fill_rect(6, 48, 116, 12, 0)
    ctext("Happy New Year", 50)


def new_year_s():
    """Seconds since midnight around New Year (negative = still to go), else None."""
    lt = local_tuple() if FESTIVE else None
    if not lt:
        return None
    if lt[1] == 12 and lt[2] == 31 and lt[3] == 23 and lt[4] >= 58:
        return (lt[4] - 60) * 60 + lt[5]
    return lt[4] * 60 + lt[5] if lt[1] == 1 and lt[2] == 1 and lt[3] == 0 and lt[4] < NEW_YEAR_MIN else None


def draw_midnight(now, s):
    if s >= 0:
        draw_new_year(now, local_tuple()[0])
        return
    oled.fill(0)
    n = str(-s)
    k = 6 if s >= -10 else 4
    big(n, 64 - 4 * k * len(n) + k // 2, 34 - 4 * k, k)
    if s < -10:
        ctext("Almost {}".format(local_tuple()[0] + 1), 2)
    oled.fill_rect(0, 62, 128 * -s // 60, 2, 1)


def draw_fest(now):
    th, n = theme_now()
    oled.fill(0)
    if th in ("xmas", "yule"):
        draw_tree(now, th)
    elif th == "newyear":
        draw_new_year(now, n)
    elif th == "advent":
        draw_wreath(now, n)
    elif th == "epiphany":
        draw_epiphany(now)
    elif th == "palm":
        draw_palm(now)
    elif th == "goodfri":
        draw_goodfriday(now)
    elif th == "easter":
        draw_easter(now)
    elif th == "eggs":
        draw_eggs(now)
    elif th == "ascension":
        draw_ascension(now)
    elif th == "pentecost":
        draw_pentecost(now)


def draw_boot(msg):
    oled.fill(0)
    ctext("Starting", 20)
    ctext(msg, 34)
    oled.show()


# ================= STARTUP =================
NAMES = ("WARMUP", "RUN", "ERROR")
log("BOOT", "Wi-Fi", "on" if USE_WIFI else "OFF", "| soft pressure",
    "on" if SOFT_PRESSURE else "OFF", "| heap", gc.mem_free())
if BOOT_MELODY:
    boot_melody()
if USE_WIFI and not NETS:
    log("WIFI", "no network configured -> Wi-Fi off")
    USE_WIFI = False
if USE_WIFI:
    try:
        wifi_start()
        wifi_connect()                    # returns right away, connection finishes in the background
    except OSError as e:
        log("WIFI", "connect error:", e)
log("BOOT", "tickers via", "Finnhub (Yahoo fallback)" if FINNHUB_KEY else "Yahoo only (no Finnhub key)")

if USE_WIFI:
    # let the radio finish its scan / connect / DHCP burst BEFORE the sensor starts measuring
    safe(draw_boot, "Wi-Fi...")
    t_w = ticks_ms()
    while not wlan.isconnected() and ticks_diff(ticks_ms(), t_w) < 10000:
        guard.alive()
        sleep_ms(100)
    log("BOOT", "Wi-Fi", "up" if wlan.isconnected() else "NOT up", "after", ticks_diff(ticks_ms(), t_w), "ms")
    sleep(1)
restart()

co2 = temp = hum = pres = None
try:
    pres = read_bme()[1]                  # so the first CO2 sample is already corrected
except (OSError, ValueError) as e:
    log("BME280", "initial read failed:", e)
inverted = False
oled_t = ticks_ms()
last_poll = last_frame = 0
start = last_sample = last_restart = ticks_ms()
last_bme = ticks_ms()
# name -> (function, ms until the next time, ms after a failure: doubles every time, up to half an hour)
JOBS = (("clock", sync_clock, NTP_EVERY_MS, 60000), ("nlalert", fetch_alerts, NL_DAY_MS, 60000), ("weather", fetch_weather, WX_EVERY_MS, 60000), ("news", fetch_news, NEWS_EVERY_MS, 120000),
        ("radar", fetch_radar, RADAR_EVERY_MS, 120000), ("verse", fetch_verse, VERSE_EVERY_MS, 600000),
        ("aurora", fetch_aurora, KP_EVERY_MS, 600000), ("ticker", fetch_ticker, TICKER_EVERY_MS, 180000))
NIGHT_JOBS = ("clock", "nlalert", "aurora")     # the night screen shows nothing of the others
due = {j[0]: ticks_ms() for j in JOBS}
due["ticker"] = ticks_add(ticks_ms(), 30000)
fails = {j[0]: 0 for j in JOBS}
job_t = 0


def job_done(ok):
    global job
    job = None
    _, _, every, again = [j for j in JOBS if j[0] == job_name][0]
    fails[job_name] = 0 if ok else min(fails[job_name] + 1, 8)
    if not ok:
        every = min(again << fails[job_name] - 1, 1800000)
    if job_name == "nlalert":
        every = NL_DAY_MS if fails[job_name] > 7 or ok and not is_night(ticks_ms()) else NL_NIGHT_MS
    if job_name == "ticker" and ok and len(quotes) < len(TICKER_FLAT):
        every = TICKER_FAST_MS
    if job_name == "radar":
        if ok and radar_missing():
            every = 0
        elif not ok and radar_ask is not None:
            every = 5000
    due[job_name] = ticks_add(ticks_ms(), every)


def job_next(now):
    for name, fn, _, _ in JOBS:
        if ticks_diff(now, due[name]) < 0 or name == "verse" and not verse_art or name == "aurora" and not (sky and clock_set) \
                or name == "nlalert" and not (NL_ALERT and clock_set):
            continue
        if name in NIGHT_JOBS or not is_night(now) or name == "radar" and radar_ask is not None or name == "weather" and not clock_set:
            return name, fn
    return "", None


next_status = ticks_add(ticks_ms(), STATUS_EVERY_MS)
next_rssi = graph_t = ticks_ms()
page, arg, page_t0 = P_CO2, 0, ticks_ms()
queue = []
cycles = 0
prev_state = WARMUP
prev_theme = (None, 0)
outage_t0 = None
t_scd_err = ticks_add(ticks_ms(), -10000)
btn_was = False
radar_ask = None         # ticks of the button press that asked for the radar
job = None               # download in progress
job_name = ""
night = False
midnight = None          # seconds around New Year, see new_year_s
last_btn_poll = ticks_ms()

# ================= MAIN LOOP =================
loop_t = ticks_ms()
while True:
    now = ticks_ms()
    guard.alive()
    guard.step("sensor")
    if ticks_diff(now, loop_t) > 500:
        log("LOOP", "screen stood still for {} ms".format(ticks_diff(now, loop_t)))
    loop_t = now
    sampled = False

    # ----- CO2 / BME280 -----
    if ticks_diff(now, last_poll) >= 1000:
        last_poll = now
        try:
            ready = scd.data_ready
            if ready:
                co2_raw, t_s, h_s = scd.measurement
                if scd_skip:
                    scd_skip, last_restart, ready = 0, now, False
                elif not CO2_MIN <= co2_raw <= CO2_MAX:
                    ready = False
                    scd_fault = "Wrong readings"
                    log("SCD4x", "ignored", co2_raw, "ppm")
            if ready:
                gap = ticks_diff(now, last_sample)
                co2, temp, hum = co2_raw, t_s, h_s
                last_sample = last_restart = now
                sampled = True
                stats["samples"] += 1
                if outage_t0 is not None:
                    log("SCD4x", "RECOVERED after {:.1f}s without data".format(
                        ticks_diff(now, outage_t0) / 1000))
                    outage_t0 = None
                try:
                    t_b, p_b, h_b = read_bme()
                    t_bme = ticks_ms()
                    temp = W_SCD * t_s + (1 - W_SCD) * t_b
                    hum = W_SCD * h_s + (1 - W_SCD) * h_b
                    pres = p_b
                except (OSError, ValueError) as e:
                    stats["bme_err"] += 1
                    log("BME280", "read failed:", type(e).__name__, e)
                if SOFT_PRESSURE and pres and 700 <= pres <= 1200:
                    co2 = int(round(co2_raw * 1013.25 / pres))   # last known pressure if BME failed
                hist.append(co2)
                if len(hist) > 12:
                    hist.pop(0)
                log("CO2", "{} ppm (raw {}) | T {:.1f} C | RH {:.0f} % | P {} | gap {:.1f}s".format(
                    co2, co2_raw, temp, hum, "{:.1f} hPa".format(pres) if pres else "--", gap / 1000))

                alarm_update(co2)
                if not graph or ticks_diff(now, graph_t) >= GRAPH_STEP_MS:
                    graph_t = now
                    graph_add(co2)
        except Exception as e:
            stats["scd_err"] += 1
            if isinstance(e, ValueError):
                stats["crc"] += 1
            if ticks_diff(now, t_scd_err) > 5000:
                t_scd_err = now
                log("SCD4x", "ERROR {}: {} | fetch {} | BME {}".format(
                    type(e).__name__, e, ago(t_fetch), ago(t_bme)))

    # ----- stall watchdog (also fires when the bus keeps erroring) -----
    if (not sampled and ticks_diff(now, last_sample) > STALL_MS
            and ticks_diff(now, last_restart) > STALL_MS):
        stats["stalls"] += 1
        if outage_t0 is None:
            outage_t0 = last_sample
        info = probe_scd()
        log("STALL", "no sample for {:.1f}s | {} | wifi {} | fetch {} | BME {} | heap {}".format(
            ticks_diff(now, last_sample) / 1000, info,
            "up" if wlan.isconnected() else "down",
            ago(t_fetch), ago(t_bme), gc.mem_free()))
        idle = "IDLE" in info               # it only goes idle by itself when its supply voltage dropped too low
        scd_fault = "Voltage dropped" if idle else "No sensor signal" if "MISSING" in info or "scan err" in info else "No new data"
        if idle:
            stats["idle"] += 1
        elif scd_fault == "No sensor signal":
            bus_clear()
        restart(idle)
        last_restart = ticks_ms()

    # ----- button -----
    guard.step("button")
    if ticks_diff(now, last_btn_poll) >= BTN_POLL_MS:
        last_btn_poll = now
        pressed = not snooze_btn.value() or bootsel_pressed()
        if pressed and not btn_was:
            if boom_t is not None:
                boom_stop()
            elif siren or alerts and not (alarm_on and snooze_t is None):
                alert_button()
            elif alarm_on:
                alarm_snooze(now)
            elif radar_ask is not None:
                radar_ask, page, page_t0 = None, P_CO2, now
            else:
                radar_ask, page, arg, page_t0 = now, P_RADAR, 0, now
                if not radar_ready(now):
                    due["radar"] = now
        btn_was = pressed

    if sampled and job is None and radar_unzip is None:
        guard.step("memory")
        radar_reserve()

    # ----- download, a few steps at a time -----
    if job is not None:
        guard.step("download", job_name)
        try:
            while ticks_diff(ticks_ms(), now) < 40:
                next(job)
        except StopIteration as e:
            job_done(e.value)
        if job is not None and ticks_diff(now, job_t) > JOB_MAX_MS:
            job.close()
            stats[job_name + "_fail"] += 1
            log("FETCH", job_name, "stopped after", ticks_diff(now, job_t), "ms")
            job_done(False)

    guard.step("Wi-Fi")
    # ----- Wi-Fi + online data (fetches right after a CO2 sample) -----
    if USE_WIFI:
        up = wlan.isconnected()
        if up != wifi_was:
            if up:
                wifi_attempt = False
                wifi_skip.clear()
                log("WIFI", "connected to", NETS[wifi_idx][0], "| ip", wlan.ifconfig()[0], "| rssi", rssi())
            else:
                log("WIFI", "not connected, status", wlan.status())
                if wifi_was:
                    wifi_try = now
            wifi_was = up
        if not up:
            if ticks_diff(now, wifi_try) > WIFI_RETRY_MS:
                if wifi_attempt:                          # that attempt failed: try another network first
                    wifi_skip[wifi_idx] = ticks_add(now, 90000)
                    log("WIFI", NETS[wifi_idx][0], "failed, status", wlan.status())
                try:
                    wlan.disconnect()
                except OSError:
                    pass
                wifi_connect()
        elif (sampled or prev_state == ERROR) and ONLINE_FETCH and job is None and midnight is None and (    # encryption still stops the screen for a moment
                page == P_CO2 and old_buf is None or night or radar_ask is not None):
            if net_fails and net_fails % 6 == 0:
                wifi_repair()
                net_fails += 1
            else:
                job_name, fn = job_next(now)
                if fn:
                    job, job_t = fetch_steps(job_name, fn), now

    if USE_WIFI and ticks_diff(now, next_rssi) >= 0:
        next_rssi = ticks_add(now, 5000)
        r = rssi()
        r = r if isinstance(r, int) else 0
        wifi_bars = 4 if r > -60 else 3 if r > -70 else 2 if r > -80 else 1 if r < 0 else 0

    # ----- state -----
    age = ticks_diff(now, last_sample)
    alarm_tick(now, age)
    alert_tick(now)
    if age > ERROR_MS:
        state = ERROR
    elif co2 is None:
        state = WARMUP
    else:
        state = RUN
    if state != prev_state:
        log("STATE", NAMES[prev_state], "->", NAMES[state])
        prev_state = state

    if state == ERROR and ticks_diff(now, last_bme) >= 2000:
        last_bme = now
        try:
            bme_fb = read_bme()
        except (OSError, ValueError) as e:
            stats["bme_err"] += 1
            log("BME280", "read failed:", type(e).__name__, e)
            bme_fb = None

    th = theme_now()
    if th != prev_theme:
        log("FEST", th[0] or "none", th[1] or "")
        prev_theme, fest_t = th, None

    midnight = new_year_s()
    party = midnight is not None and midnight >= -60 and not alarm_on and not alerts
    if party and NEW_YEAR_SOUND and BUZZER_ENABLED:
        if boom is None and -50 <= midnight < -5:
            safe(boom_load)
        elif boom and boom_t is None and -3 <= midnight < 0:
            safe(boom_start, now)
    if boom_t is not None and ticks_diff(now, boom_t) > BOOM_MS:
        boom_stop()
    night = is_night(now) and not alarm_on and not alerts and not party
    led_scale = NIGHT_LED if night else DAY_LED
    want = night_oled(now) if night else DAY_OLED
    if oled_bad and ticks_diff(now, oled_t) > 1000 or ticks_diff(now, oled_t) > 60000:
        oled_t, oled_bad = now, False
        safe(oled_refresh)
    if want != contrast and not oled_bad:
        contrast = want
        safe(oled_brightness, want, night)

    led_update(now, state, co2, age)

    # ----- periodic status summary -----
    if ticks_diff(now, next_status) >= 0:
        next_status = ticks_add(now, STATUS_EVERY_MS)
        for k in due:                        # the tick counter turns over after 6 days without Wi-Fi
            if ticks_diff(now, due[k]) > 3600000:
                due[k] = now
        if radar_t is not None and not radar_ready(now):
            radar_t = None
        if quotes and ticks_diff(now, quotes_t) > OLD_MS:
            quotes.clear()
        log("STATUS", ("wifi {} rssi {} | samples {} stalls {} idle-resets {} restarts {} | "
                       "scd_err {} (crc {}) bme_err {} oled_err {} | weather {}/{} news {}/{} | "
                       "clock {}/{} | ticker {}/{} | heap {} | night {}").format(
            "up" if wlan.isconnected() else "down", rssi(),
            stats["samples"], stats["stalls"], stats["idle"], stats["restarts"],
            stats["scd_err"], stats["crc"], stats["bme_err"], stats["oled_err"],
            stats["weather_ok"], stats["weather_fail"], stats["news_ok"], stats["news_fail"],
            stats["clock_ok"], stats["clock_fail"], stats["ticker_ok"], stats["ticker_fail"],
            gc.mem_free(), night))

    # ----- page rotation (only CO2 and its graph when air is bad) -----
    bad_air = state == RUN and co2 >= CO2_HIGH
    if alarm_on or alerts:
        radar_ask = None
    if radar_ask is not None:
        if not radar_ready(now) and ticks_diff(now, radar_ask) < 30000:
            page_t0 = now
        elif ticks_diff(now, page_t0) >= SHOW_MS[P_RADAR] or not radar_ready(now):
            radar_ask, page, page_t0 = None, P_CO2, now
    elif state == WARMUP or alarm_on or alerts or (bad_air and page not in (P_CO2, P_GRAPH)):
        page, arg, page_t0 = P_CO2, 0, now
        del queue[:]
    elif night:                              # only the clock is on: no pages, but it does mention meteors and aurora
        if page != P_CO2 or ticks_diff(now, page_t0) >= SHOW_MS[P_CO2]:
            page, arg, page_t0 = P_CO2, 0, now
            del queue[:]
            if sky and clock_set:
                sky_look()
    elif ticks_diff(now, page_t0) >= SHOW_MS[page]:
        if page == P_CO2:
            cycles += 1
            queue.extend(pick_page(now, cycles) if not bad_air else [(P_GRAPH, 0)] if len(graph) >= 8 else [])
        if queue:
            page, arg = queue.pop(0)
        else:
            page, arg = P_CO2, 0
        page_t0 = now

    # ----- draw -----
    guard.step("drawing")
    if ticks_diff(now, last_frame) >= (20 if old_buf is not None else 50 if party else 100):
        last_frame = now
        show_alert = alerts and (siren or not alarm_on or now // 4000 % 2)
        if show_alert:
            safe(draw_alert, now)
        elif radar_ask is not None:
            safe(draw_radar, now)
        elif party:
            safe(draw_midnight, now, midnight)
        elif state == WARMUP:
            safe(draw_warmup, now, start)
        elif night:
            safe(draw_night, state)
        elif page == P_GRAPH:
            safe(draw_graph)
        elif page == P_WX:
            safe(draw_weather, now)
        elif page == P_RAIN:
            safe(draw_rain, now)
        elif page == P_RADAR:
            safe(draw_radar, now)
        elif page == P_FEST:
            safe(draw_fest, now)
        elif page == P_NEWS:
            safe(draw_news, now, arg)
        elif page == P_TICK:
            safe(draw_ticker, now, arg)
        elif page == P_VERSE:
            safe(draw_verse, now, arg)
        elif page >= P_MOON:
            safe(sky.draw, page - P_MOON, ticks_diff(now, page_t0))
        elif state == RUN:
            safe(draw_run, now, co2, temp, hum, pres, age)
        else:
            safe(draw_fallback, now, age)
        safe(present, now, ("alert", alert_part(now)) if show_alert else (state, page, arg if page != P_VERSE else 0) if not party else "party")      # the pillars stay for the next part
        inv = bool(siren or state == RUN and alarm_on) and (now // 500) % 2 == 1
        if inv != inverted:
            safe(oled.invert, inv)
            inverted = inv

    guard.step("pause")
    sleep_ms(10)