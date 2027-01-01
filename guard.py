"""Restarts the Pico when the program hangs or crashes, and notes in errors.txt what it was doing."""
import machine, os, sys, time

LIMIT_MS = 30000             # looking for Wi-Fi networks can take a few seconds
FILE = "errors.txt"
STEPS = ("starting", "sensor", "button", "memory", "download", "address lookup", "encryption", "clock", "Wi-Fi", "drawing", "pause")
JOBS = ("", "clock", "weather", "news", "radar", "verse", "aurora", "ticker", "nlalert")
REG = 0x40058000             # watchdog; its scratch registers survive a restart
STEP, TIME, COUNT, MARK = REG + 0x0C, REG + 0x10, REG + 0x14, REG + 0x18
RUNNING = 0x50494330

last = started = 0
noted = -2000
wdt = timer = None


def alive():
    global last, noted
    now = time.ticks_ms()
    if time.ticks_diff(now, noted) > 1000:
        noted = now
        machine.mem32[TIME] = int(time.time())
    last = now
    if timer and time.ticks_diff(last, started) > 600000:
        machine.mem32[COUNT] = 0


def step(name, job=""):
    machine.mem32[STEP] = STEPS.index(name) | (JOBS.index(job) if job in JOBS else 0) << 8


def feed(_):
    if time.ticks_diff(time.ticks_ms(), last) < LIMIT_MS:
        wdt.feed()


def note(text, error=None):
    n = machine.mem32[COUNT] + 1
    machine.mem32[COUNT] = n
    s = machine.mem32[STEP]
    t = time.gmtime(machine.mem32[TIME])
    job = JOBS[min(s >> 8 & 15, len(JOBS) - 1)]
    line = "{}-{:02d}-{:02d} {:02d}:{:02d}:{:02d} UTC  {} during: {}{}".format(
        *t[:6], text, STEPS[min(s & 255, len(STEPS) - 1)], " (" + job + ")" if job else "")
    print("[GUARD]", line)
    if n > 5:                # the same problem over and over would wear out the flash
        return
    try:
        try:
            if os.stat(FILE)[6] > 8000:
                os.remove(FILE)
        except OSError:
            pass
        with open(FILE, "a") as f:
            f.write(line + "\n")
            if error:
                sys.print_exception(error, f)
    except OSError as e:
        print("[GUARD] could not save it:", e)


def stop():
    if timer:
        timer.deinit()
    machine.mem32[REG + 0x3000] = 1 << 30
    machine.mem32[MARK] = 0


def run():
    global wdt, timer, started
    if machine.mem32[MARK] == RUNNING and machine.reset_cause() == machine.WDT_RESET:
        note("hung")
    elif machine.mem32[MARK] != RUNNING + 1:
        machine.mem32[COUNT] = 0
    alive()
    started = last
    step("starting")
    wdt = machine.WDT(timeout=8000)
    timer = machine.Timer(period=1000, callback=feed, hard=True)
    machine.mem32[MARK] = RUNNING
    try:
        import co2
    except (KeyboardInterrupt, SystemExit):
        stop()
        raise
    except BaseException as e:
        sys.print_exception(e)
        note("crashed", e)
        n = machine.mem32[COUNT]
        stop()
        time.sleep(10)
        machine.mem32[COUNT], machine.mem32[MARK] = n, RUNNING + 1
        machine.reset()
