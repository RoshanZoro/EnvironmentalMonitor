"""Makes sound.bin, the New Year fireworks for the buzzer:  python sound_art.py"""
import array
import pathlib
import random
import struct

RATE, SECONDS = 400, 17.5
CLOCK = 125_000_000 / 64
random.seed(4)
n = int(RATE * SECONDS)
freq, volume, launch = [0] * n, [0] * n, []


def put(at, f, v):
    i = round(at * RATE)
    if 0 <= i < n:
        freq[i], volume[i] = f, v


def beep(at, length, f, v=.5, end=.5):
    m = round(length * RATE)
    for i in range(m):
        put(at + i / RATE, f, v + (end - v) * i / m)


def whistle(at, length=.7):
    top = random.uniform(3300, 4300)
    for i in range(round(length * RATE)):
        k = i / (length * RATE)
        put(at + i / RATE, 1100 + (top - 1100) * k ** .8 + (60 if i // 5 % 2 else -60), .5 - .3 * k)


def bang(at, length=.55):
    m = round(length * RATE)
    for i in range(m):
        k = i / m
        put(at + i / RATE, random.uniform(500, 1200 + 3800 * (1 - k) ** 1.5), .5 * (1 - k) ** 1.4 + .01)


def crackle(at, length):
    for i in range(round(length * RATE)):
        if random.random() < .28 * (1 - i / (length * RATE)):
            put(at + i / RATE, random.uniform(2500, 5000), .4)


for s in range(3):
    beep(s, .12, 2000)
beep(3, .7, 2800, .5, .3)
for a, tail in ((3.8, 1.0), (6.0, .5), (7.5, .4), (8.7, 1.1), (11.0, .3), (12.1, 0)):
    launch.append(a)
    whistle(a)
    bang(a + .7)
    if tail:
        crackle(a + 1.25, tail)
for a in (13.1, 13.6, 14.05, 14.45):
    launch.append(a - .35)
    whistle(a, .25)
    bang(a + .25, .22)
launch.append(14.2)
whistle(14.85, .2)
bang(15.05, .9)
crackle(15.9, 1.5)

launch.sort()
top = array.array("H", [round(CLOCK / f) - 1 if f else 1000 for f in freq])
level = array.array("H", [round((t + 1) * v) for t, v in zip(top, volume)])
ms = [int(a * 1000) for a in launch]
data = struct.pack("<HH%dH" % len(ms), len(ms), n, *ms) + top.tobytes() + level.tobytes()
pathlib.Path(__file__).with_name("sound.bin").write_bytes(data)
print("sound.bin", len(data), "bytes")
